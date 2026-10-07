"""Фазы рейтинга: таблица лиги по отрезку серии (неделя 12, `PROPOSALS.md` §2).

Проверяются четыре критерия приёмки этапа 4 — таблица по турам фазы, совпадение «за всю
серию» с сегодняшней, невидимость не начавшейся фазы, действие правки границ без релиза, —
и два решения kickoff, которых в критериях нет, но цена у которых выше: границы считаются по
ДЕДЛАЙНУ (иначе месячное имя фазы врёт на непоследовательном календаре КПЛ) и колонки тура
считаются ВНУТРИ фазы (иначе над суммой фазы стоят очки чужого тура).

Таблица проверяется через контракт, а не через сервис: фильтр — часть контракта, и отказ
несуществующей фазе виден только ответом целиком.
"""

from datetime import datetime, timedelta
from typing import Any

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken

from apps.fantasy import leagues as league_services
from apps.fantasy.models import (
    FantasyLeague,
    FantasyPhase,
    FantasyRound,
    FantasyRoundScore,
    FantasySeries,
    FantasyTeam,
)

SERIES_CURRENT = "/api/v1/fantasy/series/current/"


def standings_url(league: FantasyLeague, phase: FantasyPhase | int | None = None) -> str:
    url = f"/api/v1/fantasy/leagues/{league.pk}/standings/"
    if phase is None:
        return url
    phase_id = phase if isinstance(phase, int) else phase.pk
    return f"{url}?phase={phase_id}"


@pytest.fixture
def api() -> Client:
    return Client()


@pytest.fixture
def active_series(series: FantasySeries) -> FantasySeries:
    series.status = FantasySeries.Status.ACTIVE
    series.save(update_fields=["status"])
    return series


@pytest.fixture
def make_player(active_series: FantasySeries):  # type: ignore[no-untyped-def]
    """Команда в текущей серии с готовым заголовком авторизации (образец — тесты лиг)."""
    created = 0

    def make(name: str | None = None) -> tuple[FantasyTeam, dict[str, str]]:
        nonlocal created
        created += 1
        user = get_user_model().objects.create_user(username=f"fan{created}", password="x")
        team = FantasyTeam.objects.create(
            user=user, series=active_series, name=name or f"Команда {created}"
        )
        return team, {"Authorization": f"Bearer {AccessToken.for_user(user)}"}

    return make


def played_round(series: FantasySeries, number: int, days: int) -> FantasyRound:
    """Сыгранный тур с дедлайном `days` дней назад — отрицательное значение уводит в будущее."""
    return FantasyRound.objects.create(
        series=series,
        round=number,
        deadline_at=timezone.now() - timedelta(days=days),
        status=FantasyRound.Status.PROVISIONAL,
    )


def upcoming_round(series: FantasySeries, number: int, days: int) -> FantasyRound:
    """Тур, до которого ещё `days` дней: дедлайн впереди, очков нет ни у кого."""
    return FantasyRound.objects.create(
        series=series,
        round=number,
        deadline_at=timezone.now() + timedelta(days=days),
        status=FantasyRound.Status.UPCOMING,
    )


def score(team: FantasyTeam, fantasy_round: FantasyRound, total: int) -> None:
    FantasyRoundScore.objects.create(team=team, round=fantasy_round, points=total, total=total)


def phase(
    series: FantasySeries, name: str, first: FantasyRound, last: FantasyRound
) -> FantasyPhase:
    return FantasyPhase.objects.create(
        series=series, name_kk=name, name_ru=name, name_en=name, first_round=first, last_round=last
    )


def overall(series: FantasySeries) -> FantasyLeague:
    """Общая лига серии — та, в которой состоят все её команды."""
    league_services.setup_series_leagues(series)
    return FantasyLeague.objects.get(series=series, kind=FantasyLeague.Kind.GLOBAL)


@pytest.mark.django_db
def test_phase_table_counts_only_its_own_rounds(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: выбрана фаза — таблица считается только по её турам.

    Порядок в фазе намеренно обратный порядку за всю серию: совпадение сумм ещё можно было бы
    объяснить случайностью, а перевёрнутый порядок мест — нет.
    """
    leader, headers = make_player(name="Алға")
    latecomer, _ = make_player(name="Батыр")
    september = played_round(active_series, 23, days=40)
    october = played_round(active_series, 24, days=5)
    score(leader, september, 90)
    score(leader, october, 1)
    score(latecomer, september, 0)
    score(latecomer, october, 50)
    autumn = phase(active_series, "Қазан", october, october)
    league = overall(active_series)

    rows = api.get(standings_url(league, autumn), headers=headers).json()["results"]

    assert [(row["team"]["name"], row["place"], row["total"]) for row in rows] == [
        ("Батыр", 1, 50),
        ("Алға", 2, 1),
    ]


@pytest.mark.django_db
def test_whole_series_is_the_table_without_the_parameter(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: «за всю серию» совпадает с сегодняшней таблицей.

    «За всю серию» — отсутствие параметра, а не фаза с особым именем: строки Overall в базе
    нет, и проверяется здесь именно это — что таблица без параметра не изменилась от
    появления фаз.
    """
    leader, headers = make_player(name="Алға")
    rival, _ = make_player(name="Батыр")
    september = played_round(active_series, 23, days=40)
    october = played_round(active_series, 24, days=5)
    score(leader, september, 90)
    score(leader, october, 1)
    score(rival, september, 0)
    score(rival, october, 50)
    phase(active_series, "Қазан", october, october)
    league = overall(active_series)

    rows = api.get(standings_url(league), headers=headers).json()["results"]

    assert [(row["team"]["name"], row["place"], row["total"]) for row in rows] == [
        ("Алға", 1, 91),
        ("Батыр", 2, 50),
    ]


@pytest.mark.django_db
def test_phase_without_a_played_round_is_not_offered_and_not_found(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: фаза ещё не началась — её нет в переключателе.

    И не просто нет в списке: прямой запрос её таблицы тоже отбивается. Иначе переключатель
    обещал бы одно, а адрес отдавал другое — а адрес у экрана таблицы диплинковый.

    «Не началась» здесь — самый коварный случай: у тура ВПЕРЕДИ уже есть строка итога. Так и
    бывает на живых данных — цену трансферов пересчёт пишет за неделю до первого матча
    (`leagues.PLAYED_STATUSES`), и фаза по признаку «есть итоги» предлагалась бы пустой.
    """
    team, headers = make_player()
    started = played_round(active_series, 23, days=5)
    ahead = upcoming_round(active_series, 24, days=-3)
    score(team, started, 40)
    score(team, ahead, -4)
    september = phase(active_series, "Қыркүйек", started, started)
    november = phase(active_series, "Қараша", ahead, ahead)
    league = overall(active_series)

    offered = api.get(SERIES_CURRENT).json()["phases"]
    refused = api.get(standings_url(league, november), headers=headers)

    assert [item["name_ru"] for item in offered] == ["Қыркүйек"]
    assert offered[0]["id"] == september.pk
    assert refused.status_code == 404
    assert refused.json()["code"] == "phase_not_found"


@pytest.mark.django_db
def test_moving_the_border_changes_the_table_without_a_release(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Критерий: администратор сдвинул границы фазы — таблица изменилась.

    То, ради чего фаза хранится строкой, а таблица считается запросом: между двумя ответами
    ниже нет ничего, кроме правки одного поля в админке.
    """
    team, headers = make_player()
    first = played_round(active_series, 23, days=40)
    second = played_round(active_series, 24, days=5)
    score(team, first, 30)
    score(team, second, 12)
    autumn = phase(active_series, "Күз", first, first)
    league = overall(active_series)

    before = api.get(standings_url(league, autumn), headers=headers).json()["results"]
    autumn.last_round = second
    autumn.save(update_fields=["last_round"])
    after = api.get(standings_url(league, autumn), headers=headers).json()["results"]

    assert before[0]["total"] == 30
    assert after[0]["total"] == 42


@pytest.mark.django_db
def test_phase_borders_follow_the_deadline_not_the_round_number(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Тур с бо́льшим номером, сыгранный раньше, принадлежит ранней фазе — не поздней.

    Ровно случай сезона-2026: тур 23 играется между 28-м и 29-м (`leagues.py`, `series.py`,
    `price_list.py`). Собери фазу по номерам — и «Қараша» получила бы тур, сыгранный в
    декабре, а имя месяца, ради которого фазы и заводятся, оказалось бы ложью.
    """
    team, headers = make_player()
    november = played_round(active_series, 28, days=30)
    december = played_round(active_series, 23, days=2)
    score(team, november, 7)
    score(team, december, 70)
    late = phase(active_series, "Желтоқсан", december, december)
    league = overall(active_series)

    rows = api.get(standings_url(league, late), headers=headers).json()["results"]

    assert rows[0]["total"] == 70


@pytest.mark.django_db
def test_round_points_and_place_change_are_counted_inside_the_phase(
    api: Client, active_series: FantasySeries, make_player: Any
) -> None:
    """Решение kickoff: под фильтром сужается вся строка, а не одна сумма.

    Фаза здесь ЗАВЕРШИЛАСЬ — за ней есть сыгранный тур. Очки за тур обязаны остаться
    последним туром фазы, а не последним туром серии: иначе над суммой, в которую этот тур не
    входит, стояло бы его число. На первом туре фазы изменения места не существует, как и на
    первом туре серии, — и это `null`, а не ноль.
    """
    leader, headers = make_player(name="Алға")
    rival, _ = make_player(name="Батыр")
    opening = played_round(active_series, 23, days=40)
    closing = played_round(active_series, 24, days=20)
    outside = played_round(active_series, 25, days=2)
    for team, points in ((leader, 10), (rival, 30)):
        score(team, opening, points)
    for team, points in ((leader, 50), (rival, 1)):
        score(team, closing, points)
    for team, points in ((leader, 0), (rival, 99)):
        score(team, outside, points)
    autumn = phase(active_series, "Қазан", opening, closing)
    league = overall(active_series)

    inside = api.get(standings_url(league, autumn), headers=headers).json()["results"]
    # Фаза из одного тура: он же и первый её тур, сравнивать внутри фазы не с чем — хотя за
    # её пределами предыдущий сыгранный тур есть, и без сужения изменение посчиталось бы.
    closing_only = phase(active_series, "Қараша", closing, closing)
    first_round_rows = api.get(standings_url(league, closing_only), headers=headers).json()[
        "results"
    ]

    assert [(row["team"]["name"], row["total"], row["round_points"]) for row in inside] == [
        ("Алға", 60, 50),
        ("Батыр", 31, 1),
    ]
    # Места после первого тура фазы: Батыр первый, Алға второй — отсюда и знаки.
    assert [row["place_change"] for row in inside] == [1, -1]
    assert [row["place_change"] for row in first_round_rows] == [None, None]


@pytest.mark.django_db
def test_phase_of_another_series_is_not_found(
    api: Client, active_series: FantasySeries, make_player: Any, tournament: Any
) -> None:
    """Фаза чужой серии не находится — как и лига чужой серии (`LeagueStandingsView`)."""
    team, headers = make_player()
    mine = played_round(active_series, 23, days=5)
    score(team, mine, 10)
    other_series = FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Көктемгі",
        name_ru="Весенняя",
        name_en="Spring",
        season=2027,
        start_round=1,
        end_round=8,
        budget=active_series.budget,
    )
    foreign_round = played_round(other_series, 1, days=5)
    foreign = phase(other_series, "Наурыз", foreign_round, foreign_round)
    league = overall(active_series)

    answer = api.get(standings_url(league, foreign), headers=headers)

    assert answer.status_code == 404
    assert answer.json()["code"] == "phase_not_found"


@pytest.mark.django_db
def test_borders_from_another_series_or_swapped_are_refused(
    active_series: FantasySeries, tournament: Any
) -> None:
    """Проверка границ живёт в `clean`, потому что смотрит в другую таблицу.

    Обе ошибки — ввод человека в админке: чужая серия в выпадающем списке туров видна, а
    порядок туров по дедлайну на глаз не читается.
    """
    early = played_round(active_series, 23, days=40)
    late = played_round(active_series, 24, days=5)
    other_series = FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Көктемгі",
        name_ru="Весенняя",
        name_en="Spring",
        season=2027,
        start_round=1,
        end_round=8,
        budget=active_series.budget,
    )
    foreign_round = played_round(other_series, 1, days=5)
    swapped = FantasyPhase(
        series=active_series, name_ru="Қазан", first_round=late, last_round=early
    )
    mixed = FantasyPhase(
        series=active_series, name_ru="Қазан", first_round=early, last_round=foreign_round
    )

    with pytest.raises(ValidationError) as swap_error:
        swapped.clean()
    with pytest.raises(ValidationError) as series_error:
        mixed.clean()

    assert "last_round" in swap_error.value.message_dict
    assert "last_round" in series_error.value.message_dict


@pytest.mark.django_db
def test_phases_of_one_series_may_not_overlap(active_series: FantasySeries) -> None:
    """Наложенные окна — не две таблицы, а тур, посчитанный дважды.

    Человек увидел бы две фазы, суммы которых молча включают одни и те же очки, а отличить
    это от задуманного не может ни `phases_of`, ни таблица лиги. Себя фаза при этом
    пересекать не должна: правка границ без их сдвига — обычное сохранение формы.
    """
    first = played_round(active_series, 23, days=40)
    middle = played_round(active_series, 24, days=20)
    last = played_round(active_series, 25, days=5)
    autumn = phase(active_series, "Қыркүйек", first, middle)
    overlapping = FantasyPhase(
        series=active_series, name_ru="Қазан", first_round=middle, last_round=last
    )
    apart = FantasyPhase(series=active_series, name_ru="Қазан", first_round=last, last_round=last)

    with pytest.raises(ValidationError) as overlap_error:
        overlapping.clean()
    apart.clean()
    autumn.clean()

    assert "first_round" in overlap_error.value.message_dict
    assert "Қыркүйек" in overlap_error.value.message_dict["first_round"][0]


@pytest.mark.django_db
def test_setup_command_groups_rounds_by_month_and_repeats_without_damage(
    active_series: FantasySeries,
) -> None:
    """Команда наполнения: месяц по дедлайну, повтор ничего не ломает.

    Второй прогон проверяется не счётчиком, а содержимым: дубль сюда не пролезет из-за
    уникальности по первому туру, а вот перезапись границ — пролезла бы.
    """
    now = timezone.now()
    for number, deadline in (
        (23, now - timedelta(days=45)),
        (24, now - timedelta(days=15)),
        (25, now - timedelta(days=5)),
    ):
        FantasyRound.objects.create(
            series=active_series,
            round=number,
            deadline_at=deadline,
            status=FantasyRound.Status.UPCOMING,
        )

    call_command("setup_fantasy_phases", active_series.pk)
    first_pass = [
        (item.name_ru, item.first_round.round, item.last_round.round)
        for item in FantasyPhase.objects.filter(series=active_series)
    ]
    call_command("setup_fantasy_phases", active_series.pk)
    second_pass = [
        (item.name_ru, item.first_round.round, item.last_round.round)
        for item in FantasyPhase.objects.filter(series=active_series)
    ]

    assert first_pass == second_pass
    # Три тура за 45, 15 и 5 дней до сегодня не попадают в один месяц никогда, и хотя бы один
    # месяц обязан собрать два тура — иначе группировка вырождается в «фаза на тур».
    assert 2 <= len(first_pass) <= 3


@pytest.mark.django_db
def test_setup_command_does_not_move_the_borders_of_a_started_phase(
    active_series: FantasySeries, make_player: Any
) -> None:
    """Начавшуюся фазу команда не трогает: по её таблице уже смотрели рейтинг.

    Сдвиг границ задним числом переписал бы то, что человек видел, — а перезапускают команду
    ради тех фаз, которые ещё впереди.
    """
    team, _ = make_player()
    opening = played_round(active_series, 23, days=2)
    same_month = played_round(active_series, 24, days=1)
    score(team, opening, 10)
    narrow = phase(active_series, "Қаңтар", opening, opening)

    call_command("setup_fantasy_phases", active_series.pk)
    narrow.refresh_from_db()

    assert narrow.last_round_id == opening.pk
    assert narrow.name_ru == "Қаңтар"
    assert same_month.pk != narrow.last_round_id


@pytest.mark.django_db
def test_setup_command_refuses_to_cover_a_hand_made_phase(active_series: FantasySeries) -> None:
    """Расчётная фаза не ложится поверх заведённой руками — и не пишет ничего до отказа.

    `update_or_create` идёт мимо `clean()`, то есть мимо `_assert_no_overlap`, и на стенде
    недели 12 расчётная «Апрель (туры 1–2)» легла поверх ручной «Апрель (2–2)»: переключатель
    показал два апреля подряд, а тур 2 попал в обе таблицы. Тур в двух фазах считается дважды,
    и отличить это от замысла не может никто.
    """
    # Оба тура обязаны попасть в ОДНУ месячную группу, иначе расчётная фаза не накроет ручную и
    # отказа не будет. «Сейчас − 10 дней» и «сейчас − 5 дней» в первые дни месяца разъезжались по
    # двум месяцам, и тест падал по календарю (CI на PR недели 13, 7 октября). Поэтому — 10-е и
    # 15-е число прошлого месяца в полдень: всегда в прошлом и всегда в одном месяце в любой
    # таймзоне.
    previous_month = timezone.localtime().replace(day=1) - timedelta(days=1)
    tenth = previous_month.replace(day=10, hour=12, minute=0, second=0, microsecond=0)
    first = FantasyRound.objects.create(
        series=active_series,
        round=1,
        deadline_at=tenth,
        status=FantasyRound.Status.UPCOMING,
    )
    last = FantasyRound.objects.create(
        series=active_series,
        round=2,
        deadline_at=tenth + timedelta(days=5),
        status=FantasyRound.Status.UPCOMING,
    )
    hand_made = phase(active_series, "Апрель", last, last)

    with pytest.raises(CommandError, match="считается дважды"):
        call_command("setup_fantasy_phases", active_series.pk)

    assert list(FantasyPhase.objects.filter(series=active_series)) == [hand_made], (
        "до отказа не записано ничего"
    )
    assert FantasyPhase.objects.filter(series=active_series, first_round=first).count() == 0


@pytest.mark.django_db
def test_setup_command_recalculates_its_own_unstarted_phase_after_a_reschedule(
    active_series: FantasySeries,
) -> None:
    """Регрессия pro-review этапа 7: перенос тура не должен спорить сам с собой.

    Фаза, которую прошлый прогон завёл АВТОМАТИЧЕСКИ, не «заведена руками» — её
    `first_round` совпадает с плановой группой, и цикл ниже её же и перепишет. Старая
    проверка исключала такую фазу из overlap только для группы С ЕЁ ЖЕ `first_round`
    (`.exclude(first_round=first)`), и падала на СОСЕДНЕЙ группе, в которую после переноса
    попал её `last_round`, — то есть ровно на том пересчёте, ради которого команду и
    перезапускают («календарь переносят, туры уезжают в соседний месяц», docstring файла).
    """
    make_aware = timezone.make_aware
    round1 = FantasyRound.objects.create(
        series=active_series,
        round=1,
        deadline_at=make_aware(datetime(2026, 3, 10, 12, 0)),
        status=FantasyRound.Status.UPCOMING,
    )
    round2 = FantasyRound.objects.create(
        series=active_series,
        round=2,
        deadline_at=make_aware(datetime(2026, 3, 20, 12, 0)),
        status=FantasyRound.Status.UPCOMING,
    )

    call_command("setup_fantasy_phases", active_series.pk)
    march = FantasyPhase.objects.get(series=active_series, first_round=round1)
    assert march.last_round_id == round2.pk, "первый прогон свёл оба тура в один март"

    # Матч тура 2 переносится в апрель — дедлайн уезжает в соседний месяц, как в жизни.
    round2.deadline_at = make_aware(datetime(2026, 4, 5, 12, 0))
    round2.save(update_fields=["deadline_at"])

    call_command("setup_fantasy_phases", active_series.pk)  # не должно падать

    march.refresh_from_db()
    assert march.last_round_id == round1.pk, "март сузился до одного тура своим же прогоном"
    april = FantasyPhase.objects.get(series=active_series, first_round=round2)
    assert april.last_round_id == round2.pk, "апрель заведён для перенесённого тура"
