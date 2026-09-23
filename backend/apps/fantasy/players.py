"""Очки и форма игрока — чтение того, что пересчёт записал в `PlayerRoundPoints`.

Отдельный модуль, а не метод вьюхи: §11 держит бизнес-логику вне DRF-вьюх, а обе витрины,
которым эти числа нужны, — прайс-лист и карточка игрока — читают их пачкой по всему списку.
Функция на игрока превратила бы шит выбора из одного запроса в пять сотен.
"""

from __future__ import annotations

from collections.abc import Sequence

from django.db.models import Sum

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


def series_points(series: FantasySeries, player_ids: list[int] | None = None) -> dict[int, int]:
    """Сумма очков игрока за всю серию: `player_id → очки`.

    Это то число, по которому игрока сравнивают перед покупкой (решение kickoff этапа 5
    недели 8): очки одного тура говорят о туре, а не об игроке, и пропустивший последний тур
    бомбардир выглядел бы по ним пустым.

    Игрока, ни разу не выходившего на поле в серии, в результате нет вовсе — по той же
    причине, что и в `points_by_player`: витрина показывает прочерк, а ноль означал бы
    сыгранные туры без единого начисления.
    """
    rows = PlayerRoundPoints.objects.filter(round__series=series)
    if player_ids is not None:
        rows = rows.filter(player_id__in=player_ids)
    # `order_by()` сбрасывает `Meta.ordering` модели: иначе её поля уехали бы в `GROUP BY` и
    # разбили бы сумму на строки по турам вместо одной на игрока (та же грабля, что в
    # `ownership.ownership`).
    return {
        row["player_id"]: row["total"]
        for row in rows.order_by().values("player_id").annotate(total=Sum("points"))
    }


def form_average(form: Sequence[int | None]) -> float | None:
    """Среднее по турам, в которых игрок ВЫХОДИЛ на поле, или `None`, если не выходил ни разу.

    Число, по которому сортируется форма (решение kickoff этапа 5 недели 8). Туры с `None`
    в него не входят: `None` означает «не играл», и подставь вместо него ноль — игрок,
    пропустивший туры по травме, провалился бы в сортировке за недели до того, как травму
    снимут, хотя о его игре это не говорит ничего.

    Округление до десятой — не косметика: клиент сортирует тот же список по этому же полю
    (§8, шит выбора), и сортируй сервер по полной дроби, а клиент по показанной — порядки
    разошлись бы на равных с виду значениях.
    """
    played = [points for points in form if points is not None]
    if not played:
        return None
    return round(sum(played) / len(played), 1)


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
    series: FantasySeries,
    player_ids: list[int] | None = None,
    *,
    rounds: list[FantasyRound] | None = None,
) -> dict[int, list[int | None]]:
    """Форма игроков: очки по последним турам серии, от раннего к позднему.

    `None` в позиции тура означает «в этом туре не играл» — в отличие от нуля, который
    означает сыгранный тур без начислений. Длина списка одинакова у всех игроков и равна
    числу взятых туров, иначе спарклайны в шите выбора не сравнить между собой.

    [rounds] — уже выбранное окно формы, а не переопределение глубины (его здесь по-прежнему
    нет, см. `form_rounds`). Витрина выбора отдаёт рядом с очками НОМЕРА этих туров
    (`price_list.PriceRow.form_round_numbers`), то есть окно ей нужно и само по себе; передай
    она его не сюда, а рядом — тот же запрос ушёл бы в базу дважды, и оба ответа собирались
    бы из разных снимков.
    """
    rounds = form_rounds(series) if rounds is None else rounds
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
