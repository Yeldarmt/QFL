"""Критерии приёмки этапа 5 недели 4: трансферы с накоплением и фишки серии (§4.1).

Серия здесь всегда из нескольких туров, и это не декорация: и накопление бесплатных
трансферов, и дифф состава определены относительно **предыдущего тура**, поэтому на одном
туре ни одно из этих правил не проверяется вовсе.

Туры заводятся с дедлайнами в будущем и в порядке, который не совпадает с порядком номеров
(тур 23 играется последним) — так же, как в живом календаре сезона-2026. Порядок игры решает
дедлайн, и тесты обязаны ловить обратное.
"""

from datetime import timedelta
from decimal import Decimal
from typing import Any

import pytest
from django.utils import timezone

from apps.catalog.models import Player, Team, Tournament
from apps.fantasy.lineup import set_squad
from apps.fantasy.models import (
    FantasyRound,
    FantasyRoundMatch,
    FantasyRoundScore,
    FantasySeries,
    FantasySquad,
    FantasyTeam,
    FantasyTransfer,
    ForeignSeriesError,
    RoundLockedError,
)
from apps.fantasy.recalculation import recalculate_round
from apps.fantasy.transfers import (
    TRANSFER_PENALTY,
    Chip,
    ChipError,
    cancel_chip,
    free_transfers_for,
    play_chip,
    wildcard_available,
)
from apps.matches.models import Match
from tests.conftest import Squad

# Схема стартовой одиннадцатки §4.1 и скамейка по одному на линию — как в тестах этапа 4.
STARTING_SCHEME = (
    Player.Position.GOALKEEPER,
    *(Player.Position.DEFENDER,) * 4,
    *(Player.Position.MIDFIELDER,) * 4,
    *(Player.Position.FORWARD,) * 2,
)
BENCH_SCHEME = (
    Player.Position.GOALKEEPER,
    Player.Position.DEFENDER,
    Player.Position.MIDFIELDER,
    Player.Position.FORWARD,
)


def _rounds(series: FantasySeries, numbers: tuple[int, ...]) -> list[FantasyRound]:
    """Туры серии с дедлайнами в порядке перечисления, все ещё открытые.

    Дедлайны идут по возрастанию в порядке аргумента, а не номера: `_rounds(series, (25, 23))`
    означает «сначала играется 25-й, потом 23-й» — ровно та раскладка, которую дал живой
    календарь сезона-2026 (решение kickoff этапа 4).
    """
    start = timezone.now() + timedelta(hours=1)
    return [
        FantasyRound.objects.create(
            series=series, round=number, deadline_at=start + timedelta(days=index)
        )
        for index, number in enumerate(numbers)
    ]


def _fifteen(squad: Squad, team: Team, extra: int = 0) -> tuple[list[Player], list[Player]]:
    """Одиннадцать стартовых и `extra` защитников про запас; скамейка — отдельным списком.

    Запасные идут следом за одиннадцатью, то есть с индекса 11: `players[11:13]` — это два
    защитника, которых можно ввести в старт вместо своих.

    Запасные именно защитники: §4.1 требует минимум трёх, но верхней границы на линию не
    ставит, поэтому защитника можно менять на защитника при любой схеме. Запасной вратарь
    дал бы в старте двух вратарей, и тест падал бы по схеме, ничего не сказав о трансферах.
    """
    starters = [squad.add(team, position) for position in STARTING_SCHEME]
    bench = [squad.add(team, position) for position in BENCH_SCHEME]
    spare = [squad.add(team, Player.Position.DEFENDER) for _ in range(extra)]
    return starters + spare, bench


def _picks(starters: list[Player], bench: list[Player]) -> dict[str, Any]:
    return {
        "starters": [player.pk for player in starters],
        "bench": [player.pk for player in bench],
        "captain_id": starters[5].pk,
        "vice_captain_id": starters[6].pk,
    }


def _empty_team(series: FantasySeries, name: str = "Құрам") -> FantasyTeam:
    """Команда без единого состава: составы выставляет сам тест через `set_squad`."""
    from django.contrib.auth import get_user_model

    user = get_user_model().objects.create_user(username=f"fan-{name}", password="x")
    return FantasyTeam.objects.create(user=user, series=series, name=name)


@pytest.mark.django_db
def test_first_round_of_the_series_is_not_fifteen_transfers(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Сбор команды — не трансферы: сравнивать пятнадцать пришедших не с чем.

    Тот же механизм на любом другом туре насчитал бы пятнадцать трансферов и −56 очков,
    поэтому случай проверяется явно, а не считается очевидным.
    """
    first, _second = _rounds(series, (25, 26))
    players, bench = _fifteen(squad, home_team)
    team = _empty_team(series)

    outcome = set_squad(team, first, **_picks(players[:11], bench))

    assert outcome.transfers == 0
    assert outcome.cost == 0
    assert not FantasyTransfer.objects.filter(team=team).exists()


@pytest.mark.django_db
def test_second_transfer_costs_four_points_when_one_is_accumulated(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """§4.1: один бесплатный трансфер, каждый сверх лимита — минус 4 очка."""
    first, second = _rounds(series, (25, 26))
    players, bench = _fifteen(squad, home_team, extra=2)
    team = _empty_team(series)
    set_squad(team, first, **_picks(players[:11], bench))

    # Два защитника уходят, два приходят: схема остаётся законной, трансферов ровно два.
    swapped = players[:1] + players[11:13] + players[3:11]
    outcome = set_squad(team, second, **_picks(swapped, bench))

    assert free_transfers_for(team, second) == 1
    assert outcome.transfers == 2
    assert outcome.cost == TRANSFER_PENALTY
    assert sorted(FantasyTransfer.objects.filter(round=second).values_list("cost", flat=True)) == [
        0,
        TRANSFER_PENALTY,
    ]


@pytest.mark.django_db
def test_free_transfers_accumulate_to_two_and_stop(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """§4.1: накопление до двух — за два пропущенных тура копится два, а не три."""
    first, second, third, fourth = _rounds(series, (25, 26, 27, 23))
    players, bench = _fifteen(squad, home_team)
    team = _empty_team(series)
    picks = _picks(players[:11], bench)
    set_squad(team, first, **picks)

    assert free_transfers_for(team, first) == 0
    assert free_transfers_for(team, second) == 1

    set_squad(team, second, **picks)
    set_squad(team, third, **picks)

    assert free_transfers_for(team, third) == 2
    assert free_transfers_for(team, fourth) == 2


@pytest.mark.django_db
def test_reverting_an_edit_before_the_deadline_costs_nothing(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Правка туда-обратно трансфером не является: дифф — множество, а не история правок.

    Здесь же проверяется, что повторная отправка состава не удваивает штраф: строки тура
    переписываются целиком, а не дописываются.
    """
    first, second = _rounds(series, (25, 26))
    players, bench = _fifteen(squad, home_team, extra=1)
    team = _empty_team(series)
    original = _picks(players[:11], bench)
    set_squad(team, first, **original)

    set_squad(team, second, **_picks(players[:1] + players[11:12] + players[2:11], bench))
    assert FantasyTransfer.objects.filter(round=second).count() == 1

    outcome = set_squad(team, second, **original)

    assert outcome.transfers == 0
    assert outcome.cost == 0
    assert not FantasyTransfer.objects.filter(round=second).exists()


@pytest.mark.django_db
def test_snapshot_never_contradicts_the_computed_remainder(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Снимок `FantasyTeam.free_transfers` обязан совпадать с расчётом на каждом шаге.

    Два источника одного числа — приглашение им разойтись, и разойдутся они на экране, где
    пользователь решает, менять ли игрока. Проверяется в трёх состояниях: свежая команда,
    команда после сбора состава и команда после потраченного трансфера.
    """
    first, second = _rounds(series, (25, 26))
    players, bench = _fifteen(squad, home_team, extra=1)
    team = _empty_team(series)

    assert team.free_transfers == free_transfers_for(team, first)

    set_squad(team, first, **_picks(players[:11], bench))
    team.refresh_from_db()
    assert team.free_transfers == free_transfers_for(team, first) == 0

    set_squad(team, second, **_picks([players[0], players[11], *players[2:11]], bench))
    team.refresh_from_db()
    assert team.free_transfers == 0
    assert free_transfers_for(team, second) == 1


@pytest.mark.django_db
def test_team_joining_mid_series_gets_its_accumulated_transfers(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Команда, собранная не в первом туре серии, — не команда с нулём бесплатных.

    Сбор состава трансферами не является, но остаток при этом настоящий: накопленный к
    этому туру, а не ноль «раз сравнивать не с чем».
    """
    _first, _second, third = _rounds(series, (25, 26, 27))
    players, bench = _fifteen(squad, home_team)
    team = _empty_team(series)

    outcome = set_squad(team, third, **_picks(players[:11], bench))

    assert outcome.transfers == 0
    assert outcome.free_left == 2
    team.refresh_from_db()
    assert team.free_transfers == 2


@pytest.mark.django_db
def test_unknown_chip_code_is_rejected(series: FantasySeries) -> None:
    """Чужой код фишки не должен молча осесть в `chips_used` и ничего не сделать."""
    fantasy_round = _rounds(series, (25,))[0]
    team = _empty_team(series)

    with pytest.raises(ChipError):
        play_chip(team, fantasy_round, "free_hit")
    assert team.chips_used == {}


@pytest.mark.django_db
def test_transfer_after_the_deadline_is_rejected(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """§4.1: после дедлайна состав заморожен, а значит и трансфер не проходит."""
    first, second = _rounds(series, (25, 26))
    players, bench = _fifteen(squad, home_team, extra=1)
    team = _empty_team(series)
    set_squad(team, first, **_picks(players[:11], bench))

    second.deadline_at = timezone.now() - timedelta(minutes=1)
    second.save(update_fields=["deadline_at"])

    with pytest.raises(RoundLockedError):
        set_squad(team, second, **_picks(players[:1] + players[11:12] + players[2:11], bench))
    assert not FantasyTransfer.objects.filter(round=second).exists()


@pytest.mark.django_db
def test_transfer_cost_is_subtracted_from_the_round_total(
    series: FantasySeries,
    match: Match,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """Штраф виден там, где пользователь смотрит очки, — в итоге тура, а не только в истории."""
    fantasy_round = _rounds(series, (23,))[0]
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters = [squad.add(home_team, position) for position in STARTING_SCHEME]
    team = fantasy_team_factory(fantasy_round, tuple(starters), captain=starters[0])
    FantasyTransfer.objects.create(
        team=team,
        round=fantasy_round,
        player_out=starters[10],
        player_in=starters[9],
        cost=TRANSFER_PENALTY,
    )

    recalculate_round(fantasy_round)

    captain_points = sum(
        entry.points
        for entry in team.points_entries.filter(
            round=fantasy_round, player=starters[0], is_voided=False
        )
    )
    score = FantasyRoundScore.objects.get(team=team, round=fantasy_round)
    assert score.transfer_cost == TRANSFER_PENALTY
    assert score.total == score.points + captain_points - TRANSFER_PENALTY


@pytest.mark.django_db
def test_triple_captain_multiplies_by_three_and_is_spent_for_the_series(
    series: FantasySeries,
    match: Match,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.1: тройной капитан даёт ×3, и второй раз в серии фишка недоступна."""
    played, upcoming = _rounds(series, (23, 26))
    FantasyRoundMatch.objects.create(round=played, match=match)
    starters = [squad.add(home_team, position) for position in STARTING_SCHEME]
    captain = starters[0]
    team = fantasy_team_factory(played, tuple(starters), captain=captain, vice_captain=starters[1])

    recalculate_round(played)
    plain = FantasyRoundScore.objects.get(team=team, round=played).total

    play_chip(team, played, Chip.TRIPLE_CAPTAIN)
    recalculate_round(played)
    tripled = FantasyRoundScore.objects.get(team=team, round=played).total

    captain_points = sum(
        entry.points
        for entry in team.points_entries.filter(round=played, player=captain, is_voided=False)
    )
    assert captain_points > 0
    assert tripled == plain + captain_points

    with pytest.raises(ChipError):
        play_chip(team, upcoming, Chip.TRIPLE_CAPTAIN)


@pytest.mark.django_db
def test_bench_boost_counts_all_fifteen(
    series: FantasySeries,
    match: Match,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.1: со «скамейкой в дело» очки всех пятнадцати идут в зачёт."""
    fantasy_round = _rounds(series, (23,))[0]
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters = [squad.add(home_team, position) for position in STARTING_SCHEME]
    bench = [squad.add(home_team, position) for position in BENCH_SCHEME]
    team = fantasy_team_factory(fantasy_round, tuple(starters), tuple(bench), captain=starters[0])

    recalculate_round(fantasy_round)
    without = FantasyRoundScore.objects.get(team=team, round=fantasy_round).points

    play_chip(team, fantasy_round, Chip.BENCH_BOOST)
    recalculate_round(fantasy_round)
    with_bench = FantasyRoundScore.objects.get(team=team, round=fantasy_round).points

    bench_points = sum(
        entry.points
        for entry in team.points_entries.filter(
            round=fantasy_round, player__in=bench, is_voided=False
        )
    )
    assert bench_points > 0
    assert with_bench == without + bench_points


@pytest.mark.django_db
def test_chip_can_be_cancelled_while_the_round_is_open(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Решение kickoff этапа 5: до дедлайна фишка снимается и снова доступна в серии."""
    first, second = _rounds(series, (25, 26))
    team = _empty_team(series)

    play_chip(team, first, Chip.TRIPLE_CAPTAIN)
    assert cancel_chip(team, first) == Chip.TRIPLE_CAPTAIN
    assert team.chips_used == {}

    play_chip(team, second, Chip.TRIPLE_CAPTAIN)
    assert team.chips_used == {Chip.TRIPLE_CAPTAIN: second.pk}

    first.deadline_at = timezone.now() - timedelta(minutes=1)
    first.save(update_fields=["deadline_at"])
    with pytest.raises(RoundLockedError):
        cancel_chip(team, first)


@pytest.mark.django_db
def test_only_one_chip_plays_in_a_round(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Совмещать фишки в одном туре нельзя (решение по ходу этапа 5, ждёт подтверждения)."""
    fantasy_round = _rounds(series, (25,))[0]
    team = _empty_team(series)
    play_chip(team, fantasy_round, Chip.TRIPLE_CAPTAIN)

    with pytest.raises(ChipError):
        play_chip(team, fantasy_round, Chip.BENCH_BOOST)

    # Повторный вызов той же фишки на том же туре — не ошибка: состояние то же самое.
    play_chip(team, fantasy_round, Chip.TRIPLE_CAPTAIN)
    assert team.chips_used == {Chip.TRIPLE_CAPTAIN: fantasy_round.pk}


@pytest.mark.django_db
def test_wildcard_is_unavailable_to_a_series_shorter_than_nine_rounds(
    series: FantasySeries,
) -> None:
    """§4.1: Wildcard только сериям длиннее восьми туров.

    Живая серия сезона-2026 — ровно этот случай: диапазон 23–30 обещает восемь туров, а
    расписание создаёт семь (тур 24 уже идёт). Ни то, ни другое девяти не достигает.
    """
    eight = _rounds(series, (23, 24, 25, 26, 27, 28, 29, 30))
    team = _empty_team(series)

    assert not wildcard_available(series)
    with pytest.raises(ChipError):
        play_chip(team, eight[0], Chip.WILDCARD)

    FantasyRound.objects.create(
        series=series, round=31, deadline_at=eight[-1].deadline_at + timedelta(days=1)
    )
    assert wildcard_available(series)
    play_chip(team, eight[0], Chip.WILDCARD)


@pytest.mark.django_db
def test_wildcard_makes_transfers_free_and_keeps_the_accumulated_one(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Wildcard: сколько угодно трансферов без штрафа, накопленные при этом не тратятся."""
    rounds = _rounds(series, (23, 24, 25, 26, 27, 28, 29, 30, 31))
    players, bench = _fifteen(squad, home_team, extra=4)
    team = _empty_team(series)
    set_squad(team, rounds[0], **_picks(players[:11], bench))
    play_chip(team, rounds[1], Chip.WILDCARD)

    # Четыре трансфера при одном бесплатном: без Wildcard это −12 очков.
    outcome = set_squad(
        team, rounds[1], **_picks(players[:1] + players[11:15] + players[5:11], bench)
    )

    assert outcome.transfers == 4
    assert outcome.cost == 0
    assert set(FantasyTransfer.objects.filter(round=rounds[1]).values_list("cost", flat=True)) == {
        0
    }
    assert free_transfers_for(team, rounds[2]) == 2


@pytest.mark.django_db
def test_wildcard_played_after_the_edit_still_clears_the_penalty(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Порядок действий пользователя не меняет цену: сначала трансферы, потом Wildcard.

    Ошибка, найденная при реализации: цена, проставленная в момент трансфера, пережила бы
    включённую следом фишку — пользователь нажал бы «безлимитные трансферы» и всё равно
    потерял бы двенадцать очков. Цена пересчитывается, а не назначается однажды.
    """
    rounds = _rounds(series, tuple(range(23, 32)))
    players, bench = _fifteen(squad, home_team, extra=4)
    team = _empty_team(series)
    set_squad(team, rounds[0], **_picks(players[:11], bench))

    swapped = _picks([players[0], *players[11:15], *players[5:11]], bench)
    assert set_squad(team, rounds[1], **swapped).cost == TRANSFER_PENALTY * 3

    play_chip(team, rounds[1], Chip.WILDCARD)
    assert set(FantasyTransfer.objects.filter(round=rounds[1]).values_list("cost", flat=True)) == {
        0
    }

    # И обратно: снятая фишка возвращает штраф, а не оставляет трансферы бесплатными.
    cancel_chip(team, rounds[1])
    assert sum(FantasyTransfer.objects.filter(round=rounds[1]).values_list("cost", flat=True)) == (
        TRANSFER_PENALTY * 3
    )


@pytest.mark.django_db
def test_transfers_are_paired_by_position_in_the_history(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Ушедший вратарь показывается в паре с пришедшим вратарём, а не с кем придётся.

    На число трансферов и на штраф это не влияет — только на то, что пользователь прочтёт
    в истории. Вратарь «в обмен» на нападающего читался бы как ошибка движка.
    """
    first, second = _rounds(series, (25, 26))
    players, bench = _fifteen(squad, home_team)
    team = _empty_team(series)
    set_squad(team, first, **_picks(players[:11], bench))

    # Нападающий заводится раньше вратаря: пара «по порядку id» дала бы вратаря в обмен на
    # нападающего, и тест поймал бы разницу между пары по позиции и парой как придётся.
    forward = squad.add(home_team, Player.Position.FORWARD)
    keeper = squad.add(home_team, Player.Position.GOALKEEPER)
    swapped = [keeper, *players[1:9], forward, *players[10:11]]
    set_squad(team, second, **_picks(swapped, bench))

    pairs = {
        (transfer.player_out_id, transfer.player_in_id)
        for transfer in FantasyTransfer.objects.filter(round=second)
    }
    assert pairs == {(players[0].pk, keeper.pk), (players[9].pk, forward.pk)}


@pytest.mark.django_db
def test_recalculation_with_a_penalty_stays_idempotent(
    series: FantasySeries,
    match: Match,
    squad: Squad,
    home_team: Team,
    fantasy_team_factory: Any,
) -> None:
    """§4.3: третий пересчёт не отличается от первого — штраф и фишка ничего не накапливают."""
    fantasy_round = _rounds(series, (23,))[0]
    FantasyRoundMatch.objects.create(round=fantasy_round, match=match)
    starters = [squad.add(home_team, position) for position in STARTING_SCHEME]
    team = fantasy_team_factory(fantasy_round, tuple(starters), captain=starters[0])
    FantasyTransfer.objects.create(
        team=team,
        round=fantasy_round,
        player_out=starters[10],
        player_in=starters[9],
        cost=TRANSFER_PENALTY,
    )
    play_chip(team, fantasy_round, Chip.TRIPLE_CAPTAIN)

    totals = []
    for _ in range(3):
        recalculate_round(fantasy_round)
        score = FantasyRoundScore.objects.get(team=team, round=fantasy_round)
        totals.append((score.points, score.transfer_cost, score.total))

    assert len(set(totals)) == 1
    assert FantasyRoundScore.objects.filter(round=fantasy_round).count() == 1


@pytest.mark.django_db
def test_carried_over_squad_makes_no_transfers(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Перенос состава снимком (этап 4) — не пятнадцать трансферов и не штраф.

    Проверяется через `set_squad`, повторяющий перенесённый состав: пользователь, открывший
    приложение и ничего не поменявший, платить не должен.
    """
    first, second = _rounds(series, (25, 26))
    players, bench = _fifteen(squad, home_team)
    team = _empty_team(series)
    picks = _picks(players[:11], bench)
    set_squad(team, first, **picks)

    FantasySquad.objects.bulk_create(
        FantasySquad(
            team=team,
            round=second,
            player_id=row.player_id,
            is_starter=row.is_starter,
            bench_order=row.bench_order,
            is_captain=row.is_captain,
            is_vice_captain=row.is_vice_captain,
        )
        for row in FantasySquad.objects.filter(team=team, round=first)
    )
    outcome = set_squad(team, second, **picks)

    assert outcome.transfers == 0
    assert outcome.free_left == 1


@pytest.mark.django_db
def test_squad_set_for_a_later_round_is_compared_with_the_last_one_the_team_has(
    series: FantasySeries, squad: Squad, home_team: Team
) -> None:
    """Дифф считается против последнего состава команды, а не против предыдущего тура.

    Составы правятся у любого открытого тура, поэтому пользователь может выставить состав
    сразу на тур после следующего. Сравнение с «предыдущим туром» находило бы там пустоту,
    а пустой прошлый состав движок читает как сбор команды — то есть пятнадцать замен
    проходили бы бесплатно, и штраф за трансферы обходился бы без единой гонки.
    """
    first, _skipped, third = _rounds(series, (25, 26, 27))
    players, bench = _fifteen(squad, home_team, extra=3)
    team = _empty_team(series)
    set_squad(team, first, **_picks(players[:11], bench))

    # Трёх защитников старта меняем на трёх запасных защитников: схема остаётся законной.
    # Трансферов три, а к третьему туру серии накоплено два бесплатных — значит один платный.
    changed = [players[0], players[11], players[12], players[13], *players[4:11]]
    outcome = set_squad(team, third, **_picks(changed, bench))

    assert outcome.transfers == 3
    assert outcome.cost == TRANSFER_PENALTY
    assert FantasyTransfer.objects.filter(team=team, round=third).count() == 3


@pytest.mark.django_db
def test_squad_cannot_be_set_in_a_round_of_another_series(
    series: FantasySeries, squad: Squad, home_team: Team, tournament: Tournament
) -> None:
    """Тур чужой серии обходил бы всё, чем серия распоряжается.

    У серии свои цены, свои правила начисления, свой порядок туров и своё накопление
    трансферов. Состав, попавший в чужой тур, считался бы по чужим правилам — и объяснить
    пользователю получившиеся очки было бы нечем.
    """
    other = FantasySeries.objects.create(
        tournament=tournament,
        name_kk="Басқа",
        name_ru="Другая",
        name_en="Other",
        season=2026,
        start_round=1,
        end_round=8,
        budget=Decimal("100.0"),
    )
    alien = FantasyRound.objects.create(
        series=other, round=1, deadline_at=timezone.now() + timedelta(hours=2)
    )
    players, bench = _fifteen(squad, home_team)
    team = _empty_team(series)

    with pytest.raises(ForeignSeriesError):
        set_squad(team, alien, **_picks(players[:11], bench))
