"""Очки и форма игрока — чтение того, что пересчёт записал в `PlayerRoundPoints`.

Отдельный модуль, а не метод вьюхи: §11 держит бизнес-логику вне DRF-вьюх, а обе витрины,
которым эти числа нужны, — прайс-лист и карточка игрока — читают их пачкой по всему списку.
Функция на игрока превратила бы шит выбора из одного запроса в пять сотен.
"""

from __future__ import annotations

from apps.fantasy.models import FantasyRound, FantasySeries, PlayerRoundPoints


def points_by_player(fantasy_round: FantasyRound) -> dict[int, int]:
    """Очки за тур по игрокам: `player_id → очки`.

    Имя не `round_points`: так уже называется расшифровка тура ОДНОЙ команды
    (`teams.round_points`), и на этапе 6 витрине понадобятся обе — тёзки столкнулись бы
    ровно там, где их различие важно.

    Игрока, не выходившего в туре на поле, в результате нет вовсе — вызывающий показывает
    прочерк, а не ноль: ноль здесь означает «сыграл и ничего не заработал».
    """
    return dict(
        PlayerRoundPoints.objects.filter(round=fantasy_round).values_list("player_id", "points")
    )


def form_rounds(series: FantasySeries) -> list[FantasyRound]:
    """Последние туры серии, за которые очки уже посчитаны, от раннего к позднему.

    Глубина — `series.form_rounds`, настройка серии, а не константа кода. Аргумента-
    переопределения здесь нет намеренно: витрине, которой понадобится своя глубина, проще
    добавить его вместе с собой, чем читать мёртвую ветку, которую никто не исполняет.

    Туры без единой строки очков не берутся: тур, который ещё не игрался, не должен
    занимать место в форме и выглядеть провалом игрока.
    """
    latest = list(
        FantasyRound.objects.filter(series=series, player_points__isnull=False)
        .distinct()
        .order_by("-round")[: series.form_rounds]
    )
    return sorted(latest, key=lambda fantasy_round: fantasy_round.round)


def player_form(
    series: FantasySeries, player_ids: list[int] | None = None
) -> dict[int, list[int | None]]:
    """Форма игроков: очки по последним турам серии, от раннего к позднему.

    `None` в позиции тура означает «в этом туре не играл» — в отличие от нуля, который
    означает сыгранный тур без начислений. Длина списка одинакова у всех игроков и равна
    числу взятых туров, иначе спарклайны в шите выбора не сравнить между собой.
    """
    rounds = form_rounds(series)
    if not rounds:
        return {}

    rows = PlayerRoundPoints.objects.filter(round__in=rounds)
    if player_ids is not None:
        rows = rows.filter(player_id__in=player_ids)

    by_player: dict[int, dict[int, int]] = {}
    for player_id, round_id, points in rows.values_list("player_id", "round_id", "points"):
        by_player.setdefault(player_id, {})[round_id] = points

    wanted = by_player if player_ids is None else dict.fromkeys(player_ids, None)
    return {
        player_id: [by_player.get(player_id, {}).get(row.pk) for row in rounds]
        for player_id in wanted
    }
