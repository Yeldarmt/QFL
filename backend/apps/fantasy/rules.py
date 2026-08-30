"""Форма набора правил начисления и его проверка.

Числа коэффициентов здесь **не живут** — только описание того, как набор устроен, и
валидатор, который ловит опечатку администратора до того, как она превратится в неверно
начисленные очки. Сами значения лежат в `ScoringRules.rules` и правятся из админки без
релиза (§4.2, §11).

Почему валидатор вообще нужен: набор хранится `JSONField` (§6.2), и форма админки его не
проверяет. Опечатка вида `"gk"` вместо `"GK"` или пропущенное правило не сломали бы
сохранение, но тихо изменили бы очки — а §1.3 ставит метрикой доверия ноль расхождений с
ручным расчётом.
"""

from typing import Any, TypeGuard

from apps.catalog.models import Player
from apps.providers.capabilities import (
    RuleCode,
    active_rule_codes,
    inactive_rule_codes,
)
from apps.providers.factory import get_provider

# Позиции, по которым коэффициент может различаться (§4.2 — таблица «событие × позиция»).
POSITIONS: tuple[str, ...] = tuple(Player.Position.values)

# Правила, у которых коэффициент зависит от позиции игрока.
POSITION_DEPENDENT: frozenset[str] = frozenset(
    {
        RuleCode.GOAL,
        RuleCode.CLEAN_SHEET,
        RuleCode.GOALS_CONCEDED,
    }
)


def required_rules() -> tuple[str, ...]:
    """Правила, которые обязаны быть в наборе, — по возможностям текущего источника.

    Список не перечисляется руками, хотя сегодня он известен: CLAUDE.md требует, чтобы
    правила активировались по `ProviderCapabilities`, и механизм для этого уже есть
    (`providers/capabilities.active_rule_codes`). Захардкоженный список означал бы, что
    переход на источник с сейвами — правка кода, а не смена настройки.

    Порядок фиксированный: сообщения валидатора не должны прыгать от запуска к запуску.
    """
    active = active_rule_codes(get_provider().capabilities)
    return tuple(code for code in RULE_ORDER if code in active)


def forbidden_rules() -> frozenset[str]:
    """Правила, которых в наборе быть не должно: источник не даёт для них данных.

    Сегодня это сейвы и отражённые пенальти — их нет ни в одном из 172 сыгранных матчей
    сезона (аудит 2026-08-28), и заказчик убрал оба решением от 2026-08-30, подняв цену
    сухого матча вратарю. Появится источник с сейвами — набор откроется сам, но цену
    сухого матча тогда придётся пересмотреть: она компенсирует их отсутствие.
    """
    return inactive_rule_codes(get_provider().capabilities)


# Порядок правил в наборе — тот же, что в таблице §4.2: так набор в админке читается
# сверху вниз как строки спецификации, а не как случайная выборка.
RULE_ORDER: tuple[str, ...] = (
    RuleCode.APPEARANCE,
    RuleCode.PLAYED_60,
    RuleCode.GOAL,
    RuleCode.ASSIST,
    RuleCode.CLEAN_SHEET,
    RuleCode.GOALS_CONCEDED,
    RuleCode.SAVES,
    RuleCode.PENALTY_SAVED,
    RuleCode.PENALTY_MISSED,
    RuleCode.YELLOW_CARD,
    RuleCode.SECOND_YELLOW,
    RuleCode.RED_CARD,
    RuleCode.OWN_GOAL,
)


class ScoringRulesError(ValueError):
    """Набор правил не пригоден к начислению."""


def validate_rules(rules: Any) -> None:
    """Проверяет набор правил целиком, накапливая все ошибки сразу.

    Ошибки собираются, а не бросаются по первой: администратор, правящий JSON руками,
    должен увидеть весь список за один заход, а не чинить его по одной опечатке за
    сохранение.
    """
    problems: list[str] = []

    if not isinstance(rules, dict):
        raise ScoringRulesError("Набор правил должен быть объектом")

    required = required_rules()
    forbidden = forbidden_rules()

    for code in required:
        if code not in rules:
            problems.append(f"нет правила {code!r}")

    for code in sorted(set(rules) - set(required)):
        if code in forbidden:
            problems.append(f"правило {code!r} не вводится: источник не отдаёт для него данных")
        else:
            problems.append(f"неизвестное правило {code!r}")

    for code, value in rules.items():
        if code not in required:
            continue
        problems.extend(_problems_in_rule(code, value))

    if problems:
        raise ScoringRulesError("; ".join(problems))


def _problems_in_rule(code: str, value: Any) -> list[str]:
    """Что не так с коэффициентом одного правила."""
    if code in POSITION_DEPENDENT:
        if not isinstance(value, dict):
            return [f"правило {code!r} зависит от позиции и должно быть объектом"]
        problems = [
            f"в правиле {code!r} нет позиции {position!r}"
            for position in POSITIONS
            if position not in value
        ]
        problems += [
            f"в правиле {code!r} неизвестная позиция {position!r}"
            for position in sorted(set(value) - set(POSITIONS))
        ]
        problems += [
            f"коэффициент {code!r}/{position!r} должен быть целым числом"
            for position, points in value.items()
            if position in POSITIONS and not _is_int(points)
        ]
        return problems

    if isinstance(value, dict):
        return [f"правило {code!r} не зависит от позиции и должно быть числом"]
    if not _is_int(value):
        return [f"коэффициент {code!r} должен быть целым числом"]
    return []


def _is_int(value: Any) -> TypeGuard[int]:
    """Целое ли число. `bool` отбрасывается: в Python он подкласс `int`, и `True`
    прошёл бы проверку, превратившись в коэффициент 1.

    `TypeGuard`, а не `bool`, чтобы проверка сужала тип у вызывающего: иначе
    `points_for` пришлось бы приводить значение вторично, повторяя ту же проверку.
    """
    return isinstance(value, int) and not isinstance(value, bool)


def points_for(rules: dict[str, Any], code: str, position: str) -> int:
    """Коэффициент правила [code] для позиции [position].

    Правило, которого в наборе нет, стоит ноль очков, а не роняет начисление: набор
    правится администратором, и пропущенный код не должен останавливать пересчёт всего
    тура. Валидатор ловит такой набор раньше — на сохранении.
    """
    value = rules.get(code)
    if value is None:
        return 0
    if isinstance(value, dict):
        position_value = value.get(position)
        return position_value if _is_int(position_value) else 0
    return value if _is_int(value) else 0
