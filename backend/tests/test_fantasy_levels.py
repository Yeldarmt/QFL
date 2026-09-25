"""Уровень аккаунта по сумме набранных очков (XP, неделя 12).

Уровень — витрина поверх очков, но врёт она так же дорого, как начисление: человек видит
подпись «Капитан» и делает вывод о своей игре. Поэтому под тестом не только перевод суммы в
ступень, но и всё, чем он может соврать молча: аккаунт без очков, сумма, ушедшая в минус
штрафами за трансферы, очки, разложенные по двум сериям, пороги, поправленные администратором
после того, как уровень уже был показан, и шкала, которой ещё нет.

Отдельным критерием идёт то, ради чего шкала лежит в БД: правка порога действует со
следующего ответа, без пересчёта и без релиза.
"""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import Client
from django.utils import translation
from rest_framework_simplejwt.tokens import AccessToken

from apps.accounts.models import User
from apps.catalog.models import Tournament
from apps.fantasy.levels import level_for, level_of, total_points_of
from apps.fantasy.management.commands.setup_scoring_rules import starting_rules
from apps.fantasy.models import (
    FantasyLevel,
    FantasyRound,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
    ScoringRules,
)

pytestmark = pytest.mark.django_db


# Укороченная шкала: тест проверяет перевод суммы в ступень, а не сам набор строк — набор
# правится администратором и живёт в `setup_fantasy_levels`.
LEVELS = ((1, "Қосалқы құрам", 0), (2, "Негізгі құрам", 40), (3, "Капитан", 120))


@pytest.fixture
def scale() -> None:
    for level, name_kk, points_from in LEVELS:
        FantasyLevel.objects.create(
            level=level,
            name_kk=name_kk,
            name_ru=f"Уровень {level}",
            name_en=f"Level {level}",
            points_from=points_from,
        )


@pytest.fixture
def user() -> User:
    return User.objects.create_user(username="fan", password="x")


def score(user: User, series: FantasySeries, round_number: int, total: int) -> None:
    """Итог тура у команды этого человека в этой серии.

    Команда заводится по требованию: `FantasyTeam` уникален по паре (пользователь, серия),
    и второй итог в той же серии обязан лечь на ту же команду.
    """
    team, _ = FantasyTeam.objects.get_or_create(
        user=user, series=series, defaults={"name": "Құрам"}
    )
    fantasy_round, _ = FantasyRound.objects.get_or_create(
        series=series,
        round=round_number,
        defaults={"deadline_at": datetime(2026, 8, 29, 12, 0, tzinfo=UTC)},
    )
    FantasyRoundScore.objects.create(team=team, round=fantasy_round, points=total, total=total)


def second_series(tournament: Tournament) -> FantasySeries:
    other = FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Көктемгі сериясы",
        name_ru="Весенняя серия",
        name_en="Spring series",
        season=2026,
        start_round=1,
        end_round=8,
        budget=Decimal("100.0"),
    )
    ScoringRules.objects.create(series=other, rules=starting_rules())
    return other


def test_level_counted_from_sum_over_all_series(
    user: User, scale: None, series: FantasySeries, tournament: Tournament
) -> None:
    """Очки складываются за все серии, а не за текущую: уровень — свойство аккаунта."""
    score(user, series, 23, 30)
    score(user, second_series(tournament), 1, 25)

    account_level = level_of(user.pk)

    assert account_level is not None
    assert account_level.total_points == 55
    assert account_level.level.level == 2


def test_level_counts_only_own_points(user: User, scale: None, series: FantasySeries) -> None:
    """Чужие итоги в сумму не попадают — иначе уровень рос бы от игры соседа."""
    other = User.objects.create_user(username="other", password="x")
    score(user, series, 23, 30)
    score(other, series, 23, 500)

    assert total_points_of(user.pk) == 30


def test_account_without_points_gets_first_level(user: User, scale: None) -> None:
    """Не играл — первый уровень, а не пустота: критерий приёмки этапа."""
    account_level = level_of(user.pk)

    assert account_level is not None
    assert account_level.total_points == 0
    assert account_level.level.level == 1


def test_negative_sum_falls_back_to_first_level(
    user: User, scale: None, series: FantasySeries
) -> None:
    """Минус от штрафов за трансферы — тоже первый уровень, а не отсутствие уровня.

    Отрицательный итог законен: `FantasyRoundScore.total` знаковый, и четыре трансфера сверх
    лимита в туре, где никто не сыграл, дают минус.
    """
    score(user, series, 23, -16)

    account_level = level_of(user.pk)

    assert account_level is not None
    assert account_level.total_points == -16
    assert account_level.level.level == 1


def test_first_level_shown_even_when_its_threshold_is_above_zero(user: User, scale: None) -> None:
    """Администратор поднял нижний порог — нижняя ступень всё равно показывается.

    Иначе профиль новичка остался бы без строки уровня от одной правки в админке.
    """
    FantasyLevel.objects.filter(level=1).update(points_from=10)

    account_level = level_of(user.pk)

    assert account_level is not None
    assert account_level.level.level == 1


def test_top_level_has_no_next(user: User, scale: None, series: FantasySeries) -> None:
    """На верхней ступени следующего порога нет — лестница кончилась, а не сломалась."""
    score(user, series, 23, 300)

    account_level = level_of(user.pk)

    assert account_level is not None
    assert account_level.level.level == 3
    assert account_level.next_level is None


def test_next_level_is_the_nearest_threshold_ahead(
    user: User, scale: None, series: FantasySeries
) -> None:
    score(user, series, 23, 45)

    account_level = level_of(user.pk)

    assert account_level is not None
    assert account_level.next_level is not None
    assert account_level.next_level.points_from == 120


def test_threshold_edge_belongs_to_the_higher_level(scale: None) -> None:
    """Порог включительно: ровно 40 очков — это уже вторая ступень."""
    reached = level_for(40)
    below = level_for(39)

    assert reached is not None and reached.level.level == 2
    assert below is not None and below.level.level == 1


def test_empty_scale_gives_no_level(user: User) -> None:
    """Шкала не заполнена — уровня нет вовсе, а не выдуманный первый без имени."""
    assert level_of(user.pk) is None


def test_admin_raising_threshold_demotes_without_recalculation(
    user: User, scale: None, series: FantasySeries
) -> None:
    """Правка порога в админке действует со следующего ответа — без релиза и без пересчёта.

    Это то самое, ради чего шкала лежит в БД: ни одна задача Celery и ни одно поле не
    трогаются, уровень просто считается заново от новых порогов.
    """
    score(user, series, 23, 50)
    before = level_of(user.pk)
    assert before is not None and before.level.level == 2

    FantasyLevel.objects.filter(level=2).update(points_from=80)

    after = level_of(user.pk)
    assert after is not None
    assert after.level.level == 1


def test_level_name_follows_interface_language(scale: None) -> None:
    """Название читается на языке интерфейса — критерий приёмки этапа."""
    account_level = level_for(0)
    assert account_level is not None

    with translation.override("kk"):
        assert account_level.level.name == "Қосалқы құрам"
    with translation.override("ru"):
        assert account_level.level.name == "Уровень 1"
    with translation.override("en"):
        assert account_level.level.name == "Level 1"


def test_scale_refuses_thresholds_that_fall_with_the_level(scale: None) -> None:
    """Третья ступень не может стоить дешевле второй.

    Лестница, по которой спускаются, набирая очки, — это опечатка в админке, и отличить её
    от замысла не может никто. Проверка связывает разные строки, поэтому живёт в `clean()`,
    а не в ограничении базы (прецедент `FantasyPhase._assert_no_overlap`).
    """
    broken = FantasyLevel.objects.get(level=3)
    broken.points_from = 20

    with pytest.raises(ValidationError):
        broken.full_clean()


def test_scale_refuses_two_levels_at_the_same_threshold(scale: None) -> None:
    """Одинаковые пороги — выбор ступени наугад."""
    broken = FantasyLevel.objects.get(level=2)
    broken.points_from = 120

    with pytest.raises(ValidationError):
        broken.full_clean()


def test_setup_command_is_idempotent() -> None:
    """Повторный запуск приводит шкалу к заявленным значениям, не создавая дублей."""
    call_command("setup_fantasy_levels")
    first = list(FantasyLevel.objects.order_by("level").values_list("level", "points_from"))

    call_command("setup_fantasy_levels")
    second = list(FantasyLevel.objects.order_by("level").values_list("level", "points_from"))

    assert first == second
    assert FantasyLevel.objects.count() == len(first)


def test_setup_command_restores_thresholds_shifted_down(scale: None) -> None:
    """Пересборка проходит через порог, занятый ещё не обновлённой ступенью.

    Администратор опустил пороги, и на середине прохода команда пытается поставить второй
    ступени порог, который пока держит третья. Ограничение отложено до коммита именно ради
    этого — без него команда падала бы на восстановлении шкалы.
    """
    FantasyLevel.objects.filter(level=2).update(points_from=10)
    FantasyLevel.objects.filter(level=3).update(points_from=40)

    call_command("setup_fantasy_levels")

    assert FantasyLevel.objects.get(level=2).points_from == 40
    assert FantasyLevel.objects.get(level=3).points_from == 120


def test_me_returns_level(user: User, scale: None, series: FantasySeries) -> None:
    """Профиль отдаёт уровень: номер, подпись тремя языками, сумму и порог следующего."""
    score(user, series, 23, 50)

    body = (
        Client()
        .get("/api/v1/me/", headers={"authorization": f"Bearer {AccessToken.for_user(user)}"})
        .json()
    )

    assert body["level"] == {
        "level": 2,
        "name": "Негізгі құрам",
        "name_kk": "Негізгі құрам",
        "name_ru": "Уровень 2",
        "name_en": "Level 2",
        "points_from": 40,
        "next_points_from": 120,
        "total_points": 50,
    }


def test_me_without_scale_has_null_level(user: User) -> None:
    """Шкалы нет — поле пустое, и профиль просто не покажет строку уровня."""
    body = (
        Client()
        .get("/api/v1/me/", headers={"authorization": f"Bearer {AccessToken.for_user(user)}"})
        .json()
    )

    assert body["level"] is None


def test_patch_me_ignores_the_level_it_was_given(user: User, scale: None) -> None:
    """Клиент присылает `level` обратно в PATCH — и это не отказ 400.

    `PatchedMe` собирается генератором с `includeIfNull`, то есть его `toJson` кладёт в тело
    `null` за каждое незаданное поле (`profile_repository.dart`). Уровень читается только на
    выход, и попытка его записать обязана молча игнорироваться, иначе правка любимого клуба
    начала бы падать от одного лишь появления поля в контракте.
    """
    response = Client().patch(
        "/api/v1/me/",
        data={"display_name": "Ерасыл", "language": "kk", "favorite_team": None, "level": None},
        content_type="application/json",
        headers={"authorization": f"Bearer {AccessToken.for_user(user)}"},
    )

    assert response.status_code == 200
    assert response.json()["level"]["level"] == 1
