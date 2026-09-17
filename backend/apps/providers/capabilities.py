"""Возможности провайдера и зависящий от них набор активных правил начисления (§5.1).

Здесь нет ни одного коэффициента: сколько очков даёт правило — решает `ScoringRules`
в базе (§11, неделя 4). Здесь только связь «правило требует таких-то данных», иначе
приложение обещало бы пользователю начисления, которых источник обеспечить не может.
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    has_lineups: bool
    has_minutes_played: bool
    has_assists: bool
    has_saves: bool
    has_own_goals: bool
    # Шестой флаг сверх примера §5.1: аудит показал, что незабитые пенальти источник
    # не отдаёт отдельным событием, и без флага это невыразимо (docs/data-audit.md §4).
    has_missed_penalties: bool
    # Седьмой флаг: травмы. В `RULE_REQUIREMENTS` он не входит — травма не правило
    # начисления, а сведение о готовности игрока к туру. Флаг нужен, чтобы отличить
    # «источник сказал, что все здоровы» от «источник про травмы не знает вовсе»: без него
    # пустая готовность читалась бы как здоровье всей лиги, и пользователь ставил бы в
    # состав игрока, который не выйдет (решение kickoff этапа 4 недели 8).
    has_injuries: bool


class RuleCode:
    """Коды правил начисления §4.2. Значения коэффициентов — в `ScoringRules`, не здесь."""

    APPEARANCE = "appearance"
    PLAYED_60 = "played_60"
    GOAL = "goal"
    ASSIST = "assist"
    CLEAN_SHEET = "clean_sheet"
    GOALS_CONCEDED = "goals_conceded"
    SAVES = "saves"
    PENALTY_SAVED = "penalty_saved"
    PENALTY_MISSED = "penalty_missed"
    YELLOW_CARD = "yellow_card"
    RED_CARD = "red_card"
    # Вторая жёлтая приходит от источника отдельным событием, а не парой «жёлтая +
    # красная» (14 случаев за сезон, аудит недели 2). Свой код нужен, чтобы правило
    # оценивалось отдельно: заказчик приравнял её к красной (−3), но это решение в
    # `ScoringRules`, и завтра оно может стать другим.
    SECOND_YELLOW = "second_yellow"
    OWN_GOAL = "own_goal"


# Правило активно, только если провайдер отдаёт нужные ему данные. Пустой набор
# требований означает «работает на любом источнике».
RULE_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    RuleCode.APPEARANCE: ("has_lineups",),
    RuleCode.PLAYED_60: ("has_minutes_played",),
    RuleCode.GOAL: (),
    RuleCode.ASSIST: ("has_assists",),
    RuleCode.CLEAN_SHEET: ("has_lineups", "has_minutes_played"),
    RuleCode.GOALS_CONCEDED: ("has_lineups", "has_minutes_played"),
    RuleCode.SAVES: ("has_saves",),
    RuleCode.PENALTY_SAVED: ("has_saves",),
    RuleCode.PENALTY_MISSED: ("has_missed_penalties",),
    RuleCode.YELLOW_CARD: (),
    RuleCode.RED_CARD: (),
    RuleCode.SECOND_YELLOW: (),
    RuleCode.OWN_GOAL: ("has_own_goals",),
}


def active_rule_codes(capabilities: ProviderCapabilities) -> frozenset[str]:
    """Правила, которые источник реально способен обеспечить.

    Остальные не вводятся, и пользователь видит актуальные правила игры, а не
    обещание, которое система выполнить не может (§4.2, §5.1).
    """
    return frozenset(
        code
        for code, requirements in RULE_REQUIREMENTS.items()
        if all(getattr(capabilities, flag) for flag in requirements)
    )


def inactive_rule_codes(capabilities: ProviderCapabilities) -> frozenset[str]:
    return frozenset(RULE_REQUIREMENTS) - active_rule_codes(capabilities)


# Вердикт аудита источника этапа 0 (docs/data-audit.md §7). Сам `ScraperProvider`
# реализуется на неделе 2, но его возможности известны уже сейчас.
KFF_SCRAPER_CAPABILITIES = ProviderCapabilities(
    has_lineups=True,
    has_minutes_played=True,  # выводятся из замен, напрямую источник их не отдаёт
    has_assists=True,
    has_saves=False,
    # Проверено 2026-08-28 на всех 172 сыгранных матчах сезона-2026 (2764 события):
    # `own_goal` — 13 событий, `missed_penalty` — 8. Сейвов и отражённых пенальти нет ни
    # одного, поэтому оба вратарских правила остаются неактивными.
    has_own_goals=True,
    has_missed_penalties=True,
    # Травм источник не отдаёт ни строкой, ни признаком (аудит 2026-08-28): готовность
    # игрока к туру он не знает, и обещать её нельзя.
    has_injuries=False,
)

# Мок объявляет только то, что реально умеет отдать: под сейвы в модели нет ни типа
# события, ни поля статистики, поэтому `has_saves=True` обещал бы данные, которых негде
# взять — и правило про сейвы «активировалось» бы в пустоту.
MOCK_CAPABILITIES = ProviderCapabilities(
    has_lineups=True,
    has_minutes_played=True,
    has_assists=True,
    has_saves=False,
    has_own_goals=True,
    has_missed_penalties=True,
    has_injuries=False,
)

# Синтетический набор «источник умеет всё» — только для проверки самой функции активации.
ALL_CAPABILITIES = ProviderCapabilities(
    has_lineups=True,
    has_minutes_played=True,
    has_assists=True,
    has_saves=True,
    has_own_goals=True,
    has_missed_penalties=True,
    has_injuries=True,
)
