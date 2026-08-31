"""Разбор query-параметров публичного API.

Правило разбора было скопировано в три вьюхи и в каждой давало 500 на нечисловом
значении (`?season=abc`), а в списке матчей ещё и расходилось со схемой: OpenAPI обещал
«по умолчанию текущий сезон», код же не подставлял ничего. Схема — источник правды
контракта (CLAUDE.md), поэтому разбор один и живёт здесь.
"""

from collections.abc import Iterable
from decimal import Decimal, InvalidOperation
from typing import Any

from rest_framework.exceptions import ValidationError


class InvalidParameterError(ValidationError):
    """Ошибка в query-параметре запроса.

    Свой класс, а не голый `ValidationError`, ради машинного кода: клиент отличает
    «неверный параметр» от «неверное тело запроса» по коду, а не по тому, какие ключи
    оказались в `fields`. Разбор параметров живёт в одном месте, поэтому и код один.
    """

    default_code = "invalid_parameter"
    default_detail = "Ошибка в параметрах запроса."


def int_param(params: dict[str, str] | Any, name: str) -> int | None:
    """Целочисленный параметр или `None`, если он не передан.

    Нечисловое значение — ошибка клиента (400), а не наша (500).
    """
    raw = params.get(name)
    if raw is None or raw == "":
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        raise InvalidParameterError({name: f"ожидается целое число, получено {raw!r}"}) from None


def choice_param(params: dict[str, str] | Any, name: str, allowed: Iterable[str]) -> str | None:
    """Параметр из закрытого списка значений.

    Незнакомое значение отбивается до запроса в БД: строка с нулевым байтом иначе
    доходила до Postgres и превращалась в 500.
    """
    raw = params.get(name)
    if raw is None or raw == "":
        return None
    allowed = tuple(allowed)
    if raw not in allowed:
        raise InvalidParameterError({name: f"допустимые значения: {', '.join(allowed)}"})
    return raw


def decimal_param(params: dict[str, str] | Any, name: str) -> Decimal | None:
    """Десятичный параметр или `None`, если он не передан.

    Заведён под `?max_price=` прайс-листа (§6.3). Через `Decimal`, а не `float`: цена
    игрока хранится `DecimalField`, и сравнение с двоичной дробью отсекало бы игрока
    ценой ровно в границу фильтра — то есть фильтр «до 5.0» терял бы пятимиллионных.

    `InvalidOperation` ловится вместе с остальными: `Decimal("abc")` бросает именно его,
    а `Decimal(None)` — `TypeError`.
    """
    raw = params.get(name)
    if raw is None or raw == "":
        return None
    try:
        value = Decimal(raw)
    except (TypeError, ValueError, InvalidOperation):
        raise InvalidParameterError({name: f"ожидается число, получено {raw!r}"}) from None
    if not value.is_finite():
        # `Decimal("NaN")` и `Decimal("Infinity")` разбираются успешно, а в SQL уезжают
        # ошибкой уровня базы, то есть пятисоткой на кривом параметре запроса.
        raise InvalidParameterError({name: f"ожидается конечное число, получено {raw!r}"})
    return value
