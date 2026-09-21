"""Критерии приёмки этапа 1 недели 4: модели фэнтези и правила начисления в БД.

Проверяется ровно то, что обещано этапом: ограничения из §6.2 стоят в базе, набор правил
валидируется, команда заполнения идемпотентна, а коэффициентов в коде нет.
"""

from decimal import Decimal
from io import StringIO
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.catalog.models import Player, Team, Tournament
from apps.fantasy.emblem import EmblemColor, EmblemSymbol, default_emblem
from apps.fantasy.management.commands.setup_scoring_rules import (
    DEFAULT_RULES,
    starting_rules,
)
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    ScoringRules,
)
from apps.fantasy.rules import (
    RULE_ORDER,
    ScoringRulesError,
    forbidden_rules,
    points_for,
    required_rules,
    validate_rules,
)
from apps.matches.models import Match
from apps.providers.capabilities import (
    ALL_CAPABILITIES,
    RuleCode,
    active_rule_codes,
)


@pytest.fixture
def series(tournament: Tournament) -> FantasySeries:
    return FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Күзгі сериясы",
        name_ru="Осенняя серия",
        name_en="Autumn series",
        season=2026,
        start_round=23,
        end_round=30,
        budget=Decimal("100.0"),
    )


@pytest.fixture
def fantasy_round(series: FantasySeries) -> FantasyRound:
    return FantasyRound.objects.create(series=series, round=23, deadline_at=timezone.now())


@pytest.fixture
def team(series: FantasySeries) -> FantasyTeam:
    user = get_user_model().objects.create_user(username="fan", password="x")
    return FantasyTeam.objects.create(user=user, series=series, name="Менің құрамым")


@pytest.fixture
def player(home_team: Team) -> Player:
    return Player.objects.create(
        team=home_team,
        first_name="Дастан",
        last_name="Сатпаев",
        position=Player.Position.FORWARD,
    )


@pytest.mark.django_db
def test_series_rounds_must_be_ordered(tournament: Tournament) -> None:
    """Серия не может кончаться раньше, чем началась."""
    with pytest.raises(IntegrityError):
        FantasySeries.objects.create(
            tournament=tournament,
            name_ru="Кривая серия",
            season=2026,
            start_round=30,
            end_round=23,
            budget=Decimal("100.0"),
        )


@pytest.mark.django_db
def test_one_team_per_user_in_series(team: FantasyTeam) -> None:
    """§6.2: одна команда на серию — иначе пользователь играет сам с собой."""
    with pytest.raises(IntegrityError):
        FantasyTeam.objects.create(user=team.user, series=team.series, name="Вторая команда")


@pytest.mark.django_db
def test_emblem_is_set_on_any_creation_path_and_survives_edits(team: FantasyTeam) -> None:
    """Эмблема появляется у команды, заведённой напрямую моделью, — не только через API.

    Так команду заводят стенд демо, `seed_fantasy_rivals` и тесты, и пустая эмблема у них
    означала бы пустое место ровно на кадрах демо. Второе: выбранная эмблема не
    перезаписывается следующим сохранением — `save()` заполняет её только при заведении.
    """
    assert team.emblem_symbol in EmblemSymbol.values
    assert team.emblem_color in EmblemColor.values

    team.emblem_symbol = EmblemSymbol.SUN
    team.name = "Күн"
    team.save()
    team.refresh_from_db()

    assert team.emblem_symbol == EmblemSymbol.SUN


def test_default_emblem_is_stable_and_spreads_over_the_set() -> None:
    """Дефолт детерминирован и не сваливает соседей по идентификатору в одну эмблему.

    Детерминированность — ради стенда: команда, заведённая заново после сброса базы,
    обязана выглядеть на кадрах так же. Разброс — ради экрана лиги: шестнадцать
    подряд заведённых команд должны различаться, иначе поле не выполняет своей работы.
    """
    assert default_emblem(7, 3) == default_emblem(7, 3)

    neighbours = {default_emblem(user_id, 1) for user_id in range(1, 17)}
    assert len(neighbours) == 16


@pytest.mark.django_db
def test_points_entry_is_not_awarded_twice(
    team: FantasyTeam, fantasy_round: FantasyRound, player: Player, match: Match
) -> None:
    """§6.2: защита от двойного начисления при повторном пересчёте."""
    award: dict[str, Any] = {
        "team": team,
        "round": fantasy_round,
        "player": player,
        "match": match,
        "event": None,
        "rule_code": RuleCode.APPEARANCE,
    }
    FantasyPointsEntry.objects.create(**award, points=1)
    with pytest.raises(IntegrityError):
        FantasyPointsEntry.objects.create(**award, points=1)


@pytest.mark.django_db
def test_bench_order_belongs_to_bench_only(
    team: FantasyTeam, fantasy_round: FantasyRound, player: Player
) -> None:
    """Порядок замены есть у скамейки и только у неё: у стартового он бессмыслен."""
    with pytest.raises(IntegrityError), transaction.atomic():
        FantasySquad.objects.create(
            team=team,
            round=fantasy_round,
            player=player,
            is_starter=True,
            bench_order=1,
        )
    with pytest.raises(IntegrityError), transaction.atomic():
        FantasySquad.objects.create(
            team=team,
            round=fantasy_round,
            player=player,
            is_starter=False,
            bench_order=None,
        )


@pytest.mark.django_db
def test_captain_is_not_also_vice(
    team: FantasyTeam, fantasy_round: FantasyRound, player: Player
) -> None:
    """Вице-капитан подменяет капитана — один игрок не может быть обоими сразу."""
    with pytest.raises(IntegrityError):
        FantasySquad.objects.create(
            team=team,
            round=fantasy_round,
            player=player,
            is_starter=True,
            is_captain=True,
            is_vice_captain=True,
        )


def test_rules_without_data_are_not_in_the_set() -> None:
    """Решение заказчика 2026-08-30: сейвов и отражённых пенальти в наборе нет.

    Источник не отдаёт их ни в одном матче сезона, и «спящее» правило показывало бы
    пользователю обещание, которое система не выполняет.
    """
    assert RuleCode.SAVES not in starting_rules()
    assert RuleCode.PENALTY_SAVED not in starting_rules()


def test_rule_set_follows_provider_capabilities() -> None:
    """Состав набора решает провайдер, а не список в коде (CLAUDE.md).

    Сегодня оба вратарских правила запрещены, потому что `has_saves=False` у обоих
    источников. Появится источник с сейвами — набор откроется сменой настройки, а не
    правкой кода; проверяется через сам механизм активации.
    """
    assert set(required_rules()) | forbidden_rules() == set(RULE_ORDER)
    assert forbidden_rules() == {RuleCode.SAVES, RuleCode.PENALTY_SAVED}
    assert active_rule_codes(ALL_CAPABILITIES) >= {RuleCode.SAVES, RuleCode.PENALTY_SAVED}


def test_starting_rules_cover_everything_the_source_can_give() -> None:
    """Стартовый набор не оставляет активное правило без коэффициента."""
    assert set(starting_rules()) == set(required_rules())


def test_goalkeeper_clean_sheet_compensates_missing_saves() -> None:
    """Вратарю за сухой матч 6, защитнику 4 — компенсация убранных сейвов."""
    clean_sheet = DEFAULT_RULES[RuleCode.CLEAN_SHEET]
    assert clean_sheet[Player.Position.GOALKEEPER] == 6
    assert clean_sheet[Player.Position.DEFENDER] == 4


def test_second_yellow_costs_as_much_as_red() -> None:
    """Вторая жёлтая приравнена к красной (решение 2026-08-30), но своим кодом."""
    assert DEFAULT_RULES[RuleCode.SECOND_YELLOW] == DEFAULT_RULES[RuleCode.RED_CARD]


def test_validator_rejects_rule_without_data() -> None:
    """Набор с сейвами не сохранится: под них нет данных."""
    broken = starting_rules() | {RuleCode.SAVES: 1}
    with pytest.raises(ScoringRulesError, match="не отдаёт для него данных"):
        validate_rules(broken)


def test_validator_reports_all_problems_at_once() -> None:
    """Администратор, правящий JSON руками, должен увидеть весь список за один заход."""
    broken = starting_rules()
    del broken[RuleCode.ASSIST]
    del broken[RuleCode.YELLOW_CARD]
    with pytest.raises(ScoringRulesError) as error:
        validate_rules(broken)
    assert "assist" in str(error.value)
    assert "yellow_card" in str(error.value)


def test_validator_rejects_unknown_position() -> None:
    """Опечатка в позиции меняла бы очки молча — её ловит валидатор."""
    broken = starting_rules()
    broken[RuleCode.GOAL] = dict(broken[RuleCode.GOAL]) | {"gk": 6}
    with pytest.raises(ScoringRulesError, match="неизвестная позиция"):
        validate_rules(broken)


def test_validator_rejects_boolean_as_coefficient() -> None:
    """`True` — подкласс `int` в Python и прошёл бы наивную проверку как коэффициент 1."""
    broken = starting_rules() | {RuleCode.ASSIST: True}
    with pytest.raises(ScoringRulesError, match="целым числом"):
        validate_rules(broken)


def test_points_lookup_reads_position_and_flat_rules() -> None:
    """Коэффициент берётся по позиции там, где правило от неё зависит."""
    assert points_for(DEFAULT_RULES, RuleCode.GOAL, Player.Position.FORWARD) == 4
    assert points_for(DEFAULT_RULES, RuleCode.GOAL, Player.Position.DEFENDER) == 6
    assert points_for(DEFAULT_RULES, RuleCode.ASSIST, Player.Position.FORWARD) == 3


def test_unknown_rule_costs_nothing_instead_of_crashing() -> None:
    """Пропущенный код не должен останавливать пересчёт целого тура."""
    assert points_for(DEFAULT_RULES, "no_such_rule", Player.Position.FORWARD) == 0


@pytest.mark.django_db
def test_admin_form_rejects_broken_rules(series: FantasySeries) -> None:
    """Точка, где ошибается человек, — форма админки, и она закрыта валидатором."""
    rules = ScoringRules(series=series, rules={"goal": 6})
    with pytest.raises(ValidationError):
        rules.full_clean()


@pytest.mark.django_db
def test_setup_command_is_idempotent(series: FantasySeries) -> None:
    """Критерий приёмки: трижды запущенная команда не меняет набор правил."""
    for _ in range(3):
        call_command("setup_scoring_rules", stdout=StringIO())

    assert ScoringRules.objects.count() == 1
    assert ScoringRules.objects.get().rules == starting_rules()


@pytest.mark.django_db
def test_setup_command_keeps_admin_edits(series: FantasySeries) -> None:
    """Повторный запуск не затирает правки администратора — для этого есть флаг."""
    call_command("setup_scoring_rules", stdout=StringIO())
    rules = ScoringRules.objects.get()
    rules.rules = starting_rules() | {RuleCode.ASSIST: 4}
    rules.save(update_fields=["rules"])

    call_command("setup_scoring_rules", stdout=StringIO())
    rules.refresh_from_db()
    assert rules.rules[RuleCode.ASSIST] == 4

    call_command("setup_scoring_rules", "--overwrite", stdout=StringIO())
    rules.refresh_from_db()
    assert rules.rules[RuleCode.ASSIST] == DEFAULT_RULES[RuleCode.ASSIST]
