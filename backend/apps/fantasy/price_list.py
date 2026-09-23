"""Строка прайс-листа целиком: цена, статистика сезона, очки, форма, владение, готовность.

Отдельный модуль, а не вьюха (§11) и не сериализатор: строку собирают ПЯТЬ источников, и
каждый из них уже написан так, чтобы отвечать сразу на список игроков (`players`,
`ownership`, `availability`). Собери их построчно — и прайс-лист, который отдаётся целиком
без пагинации, превратился бы из одного ответа в сотни запросов. Число запросов здесь не
зависит от числа строк, и это закреплено тестом.

Пустое поле и ноль в строке значат разное, и это главное её свойство. `points`, `form` и
`availability` пусты, когда сказать нечего: игрок не выходил на поле, тура ещё нет, сведений
о готовности не поступало. Ноль в очках означает «сыграл и ничего не заработал», и подменять
им «не играл» значит врать в форме (решение kickoff этапа 3 недели 8).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from apps.fantasy import availability as availability_service
from apps.fantasy import ownership as ownership_service
from apps.fantasy import players as player_points
from apps.fantasy import series as series_selectors
from apps.fantasy.availability import Availability
from apps.fantasy.models import FantasySeries, PlayerPrice
from apps.standings.models import PlayerSeasonStats


@dataclass(frozen=True)
class PriceRow:
    """Одна строка витрины выбора игрока: цена серии плюс всё, по чему игрока выбирают."""

    entry: PlayerPrice
    season_stats: PlayerSeasonStats | None
    points: int | None
    form: list[int | None]
    # Номера туров формы едут В СТРОКЕ, рядом с самими числами, хотя список одинаков у всех
    # игроков и в ответе повторяется столько раз, сколько в нём строк. Это плата за
    # атомарность: на серии (где список лежал бы единожды) он кешируется клиентом отдельным
    # ключом от прайс-листа (`price_list_repository.dart`), окно формы сдвигается с каждым
    # досчитанным туром — и склейка свежих очков со старыми номерами подписала бы очки тура
    # чужим номером молча. Найдено pro-review этапа 1 недели 10; замер цены — 382 строки
    # по пять чисел, около 15 КБ на ответ.
    form_round_numbers: list[int]
    form_average: float | None
    ownership: float | None
    availability: Availability | None


# Порядки, которые считает этот модуль, а не выборка. Цена и фамилия остаются в SQL (фамилия —
# коллацией по языку запроса, `catalog/0003`), а эти три в SQL не выражаются: владение
# приходит словарём из `GROUP BY` по всей серии, а формы как числа в базе нет вовсе — она
# список по турам (решение kickoff этапа 5 недели 8).
_SORT_VALUES: dict[str, Callable[[PriceRow], float | None]] = {
    "points": lambda row: None if row.points is None else float(row.points),
    "form": lambda row: row.form_average,
    "ownership": lambda row: row.ownership,
}

# Обе стороны каждого порядка, как у цены: `points` — по возрастанию, `-points` — по убыванию.
SORTS: tuple[str, ...] = tuple(direction + name for name in _SORT_VALUES for direction in ("", "-"))


def rows(
    series: FantasySeries, prices: Sequence[PlayerPrice], sort: str | None = None
) -> list[PriceRow]:
    """Строки прайс-листа в порядке `sort`, если он из `SORTS`, иначе в порядке выборки.

    Порядок разделён между выборкой и этим модулем намеренно и ровно по одной границе: то,
    что выражается в SQL, сортирует база, остальное — здесь, уже по собранным строкам.
    Перечисление порядков вьюхи собирается из обеих половин (`PRICE_LIST_SORTS`), чтобы
    добавленный порядок нельзя было завести в одной половине и забыть в другой.
    """
    player_ids = [price.player_id for price in prices]
    season_stats = _season_stats(series, player_ids)
    points = player_points.series_points(series, player_ids)
    # Окно формы выбирается ОДИН раз и отдаётся обеим половинам — очкам и номерам туров:
    # два вызова означали бы два одинаковых запроса и, теоретически, два разных снимка.
    form_window = player_points.form_rounds(series)
    form = player_points.player_form(series, player_ids, rounds=form_window)
    form_round_numbers = [fantasy_round.round for fantasy_round in form_window]
    shares = ownership_service.ownership(series)
    statuses = _availability(series, player_ids)

    built = [
        PriceRow(
            entry=price,
            season_stats=season_stats.get(price.player_id),
            points=points.get(price.player_id),
            form=form.get(price.player_id, []),
            # Один и тот же список на все строки: окно у них общее по построению, и копия
            # на строку стоила бы памяти, ничего не давая — строки неизменяемы.
            form_round_numbers=form_round_numbers,
            form_average=player_points.form_average(form.get(price.player_id, [])),
            ownership=shares.share(price.player_id),
            availability=statuses.get(price.player_id),
        )
        for price in prices
    ]
    return _ordered(built, sort)


def _season_stats(series: FantasySeries, player_ids: list[int]) -> dict[int, PlayerSeasonStats]:
    """Статистика за сезон СЕРИИ, по строке на игрока.

    Не через `Player.season_stats`: связь хранит все сезоны игрока, и `many=True` по ней
    означал бы запрос на строку прайс-листа. У кого строки нет, у того в ответе `null` —
    пустые поля, а не нули, потому что ноль здесь утверждал бы сыгранный сезон без единого
    действия (§6.3).
    """
    stats = PlayerSeasonStats.objects.filter(
        player_id__in=player_ids,
        tournament_id=series.tournament_id,
        season=series.season,
    )
    return {row.player_id: row for row in stats}


def _availability(series: FantasySeries, player_ids: list[int]) -> dict[int, Availability]:
    """Готовность к ближайшему туру, принимающему правки, — тому, на который собирают состав.

    Тур берётся по дедлайну, а не по номеру: в сезоне-2026 тур 23 играется между 28-м и 29-м
    (`series.current_round`, решение kickoff этапа 4 недели 8).

    Когда открытых туров не осталось, статусов нет вовсе: дисквалификация выводится из
    календаря конкретного тура, и без тура утверждать о готовности нечего. Очки за серию при
    этом продолжают считаться — они от тура не зависят (решение kickoff этапа 5 недели 8).
    """
    fantasy_round = series_selectors.current_round(series)
    if fantasy_round is None:
        return {}
    return availability_service.availability_for_round(fantasy_round, player_ids)


def _ordered(built: list[PriceRow], sort: str | None) -> list[PriceRow]:
    """Порядок по очкам, форме или владению. Чужой порядок не трогается — он задан выборкой."""
    if sort is None:
        return built
    value_of = _SORT_VALUES.get(sort.lstrip("-"))
    if value_of is None:
        return built
    descending = sort.startswith("-")

    def position(row: PriceRow) -> tuple[int, float, int]:
        """Пусто — в хвост обоих направлений, равные значения — по `pk`.

        Пустое поле не «худшее» и не «лучшее»: у игрока, который не выходил на поле, очков
        нет, а не ноль, и в начале списка по возрастанию он оказался бы впереди тех, кто
        играл и заработал меньше всех. `pk` в хвосте — та же гарантия устойчивости, что у
        порядков выборки, и он остаётся возрастающим в обе стороны: переворачивается
        значение, а не весь ключ.
        """
        value = value_of(row)
        if value is None:
            return (1, 0.0, row.entry.pk)
        return (0, -value if descending else value, row.entry.pk)

    return sorted(built, key=position)
