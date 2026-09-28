"""Места «1, 1, 3»: общий алгоритм для двух мест продукта, считающих ранг в Python.

Правило одно на весь продукт (kickoff этапа 5 недели 5): равные суммы делят место,
следующее за ними пропускается. `recalculation._ranks` (место за тур по итогам, ключ —
одно число) и `battle._placed` (место в таблице битвы, ключ — пара «очки, сумма средних»)
были одним и тем же алгоритмом с разной формой ключа — вынесены сюда финальным дедуп-пассом
недели 12 (`pro-review whole-branch`).

`leagues.standings()`/`_ahead` сюда НЕ входят — там место считается оконной функцией SQL
`Rank()`, ради пагинации без подъёма всей лиги в память (обоснование — докстрока
`leagues.py`); это другой слой исполнения, а не тот же алгоритм на Python.
"""

from collections.abc import Callable, Iterable, Iterator
from typing import Any, TypeVar

T = TypeVar("T")


def rank_by(
    items: Iterable[T],
    sort_key: Callable[[T], Any],
    rank_key: Callable[[T], Any],
) -> Iterator[tuple[T, int]]:
    """Разложить [items] по местам: равный [rank_key] — общее место, следующее пропускается.

    [sort_key] задаёт порядок (может быть шире [rank_key] — например, нести идентификатор
    как последний разряд тай-брейка для стабильного порядка внутри одного места, как это
    делает `battle._placed`); [rank_key] задаёт, что считается «тем же местом». Разница
    между ними и была той самой «формой ключа», из-за которой правило когда-то казалось
    несводимым в одну функцию.

    Однопроходно (`enumerate` по уже отсортированному), а не повторным `.index()` по месту
    на каждую строку — так удобно было изначально в `battle._placed`, но это O(n²) там, где
    достаточно O(n log n) на саму сортировку.
    """
    ordered = sorted(items, key=sort_key)
    previous: Any = object()  # сигнальное значение: не совпадёт ни с одним реальным ключом
    place = 0
    for position, item in enumerate(ordered, start=1):
        key = rank_key(item)
        if key != previous:
            place = position
            previous = key
        yield item, place
