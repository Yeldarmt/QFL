"""Аномалии данных фэнтези (§7) — то, что раньше находила бы только ручная сверка.

Две проверки, выбранные на kickoff этапа 4 недели 13:

1. **Очки тура против независимого счёта.** Метрика доверия §11 — ноль расхождений с ручным
   расчётом, но ручного расчёта живого тура не существует: `scripts/verify_fantasy_round`
   держит ручные таблицы только для туров 1 и 2. Поэтому каждый незафиксированный тур
   пересчитывается независимым кодом (`independent_scoring`, ничего не берёт из движка) и
   сравнивается с тем, что движок записал: очки игрока за тур и начисления каждой команде,
   которая его держит. Ручная таблица остаётся нижним якорем: её на фикстуре чистого стенда
   сверяет `tests/test_fantasy_hand_anchor.py`.
2. **Целостность сыгранного матча.** Матч завершён, а состава клуба нет или голов в событиях
   не столько, сколько в счёте. Движок такое не заметит: игроки без заявки и голы без
   события молча дают ноль очков (§11: неразрешённое событие ingest не сохраняет).

**Алерт — только на расхождение, увиденное два прохода подряд.** Данные меняются под руками:
ingest пишет события каждые 30 секунд, движок пересчитывает тур раз в 5 минут, и проверка,
попавшая между ними, увидела бы «расхождение», которое следующий пересчёт снимет сам. По
времени изменения это не отсечь: `upsert_match` обновляет `updated_at` матча на каждом проходе
ingest, даже без изменений. Устойчивость же отсекает: гонка между двумя проходами не держится,
ошибка движка — держится. Тот же набор проблем повторно не шлётся; исчезла — состояние
сбрасывается, и вернувшаяся проблема снова дойдёт до чата.
"""

import logging
from dataclasses import dataclass, field

from django.core.cache import cache

from apps.catalog.models import Player
from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasySquad,
    PlayerPrice,
    PlayerRoundPoints,
    ScoringRules,
)
from apps.matches.models import Match
from apps.monitoring.alerts import SOURCE_FANTASY, AlertKind, send_alert
from apps.monitoring.independent_scoring import (
    TYPE_OWN_GOAL,
    TYPES_SCORING,
    MatchData,
    appeared_in,
    live_points_by_player,
    load_match,
    round_points,
)

logger = logging.getLogger(__name__)

# Сколько строк расхождений попадает в сообщение: Telegram режет текст на 4096 символах, а
# полный список всё равно читается из лога или повторной сверкой.
MESSAGE_LINES = 10

# Состояние подтверждения живёт месяц: дольше незафиксированный тур не держится, а устойчивая
# проблема, пережившая месяц, заслуживает напоминания.
STATE_TIMEOUT_SEC = 30 * 24 * 60 * 60


@dataclass(frozen=True, slots=True)
class PointsMismatch:
    """Одно расхождение: чьи очки, где записаны, что у движка, что у независимого счёта.

    `team_id` пуст у очков игрока за тур (`PlayerRoundPoints`) и заполнен у начислений команде.
    """

    player_id: int
    team_id: int | None
    engine: int | None
    expected: int | None


@dataclass
class FantasyAudit:
    """Итог одного прохода — для лога задачи и ручного запуска."""

    rounds_checked: int = 0
    rounds_skipped: int = 0
    mismatched_rounds: list[int] = field(default_factory=list)
    incomplete_matches: list[int] = field(default_factory=list)
    alerts: int = 0


def audit_fantasy_data() -> FantasyAudit:
    """Проверить все незафиксированные туры и сыгранные матчи в них."""
    result = FantasyAudit()
    seen_matches: set[int] = set()
    rounds = (
        FantasyRound.objects.exclude(status=FantasyRound.Status.FINAL)
        .select_related("series")
        .order_by("series", "round")
    )
    for fantasy_round in rounds:
        matches = list(
            Match.objects.filter(fantasy_rounds__round=fantasy_round)
            .select_related("home_team", "away_team")
            .prefetch_related("events", "lineups")
            .order_by("pk")
        )
        _audit_matches(matches, result, seen_matches)

        mismatches = audit_round_points(fantasy_round, matches)
        if mismatches is None:
            result.rounds_skipped += 1
            continue
        result.rounds_checked += 1
        if mismatches:
            result.mismatched_rounds.append(fantasy_round.pk)
        if _confirmed(f"monitoring:points:{fantasy_round.pk}", _signature(mismatches)):
            _alert_mismatches(fantasy_round, mismatches)
            result.alerts += 1
    return result


def audit_round_points(
    fantasy_round: FantasyRound, matches: list[Match]
) -> list[PointsMismatch] | None:
    """Расхождения движка с независимым счётом. `None` — тур сейчас не проверяется.

    Тур с идущим матчем не проверяется: очки в нём меняются каждую минуту, и движок,
    пересчитывающий раз в 5 минут, отстаёт от данных по построению, а не по ошибке.
    """
    if any(match.status in Match.LIVE_STATUSES for match in matches):
        return None
    rules = (
        ScoringRules.objects.filter(series_id=fantasy_round.series_id)
        .values_list("rules", flat=True)
        .first()
    )
    if rules is None:
        # Движок на такой серии падает сам (`series.scoring_rules` бросает `DoesNotExist`),
        # и это громко в логе пересчёта. Второй алерт о том же ничего не добавит.
        logger.warning("Серия %s без правил начисления — тур не сверяется", fantasy_round.series_id)
        return None

    # Позиции — вход, а не проверяемый код: те, что серия заморозила ценой, как у движка.
    positions = dict(
        PlayerPrice.objects.filter(series_id=fantasy_round.series_id).values_list(
            "player_id", "position"
        )
    )
    data = [load_match(match) for match in matches]
    expected = _expected_points(data, rules, positions)

    mismatches: list[PointsMismatch] = []
    recorded = dict(
        PlayerRoundPoints.objects.filter(round=fantasy_round).values_list("player_id", "points")
    )
    for player_id in sorted(recorded.keys() | expected.keys()):
        if recorded.get(player_id) != expected.get(player_id):
            mismatches.append(
                PointsMismatch(player_id, None, recorded.get(player_id), expected.get(player_id))
            )

    # Начисления команде — то, из чего складывается итог пользователя. Нулевые не хранятся,
    # поэтому отсутствие строк у владельца означает ноль, а не «не проверено».
    team_points: dict[tuple[int, int], int] = {}
    for team_id, player_id, points in FantasyPointsEntry.objects.filter(
        round=fantasy_round, is_voided=False
    ).values_list("team_id", "player_id", "points"):
        team_points[(team_id, player_id)] = team_points.get((team_id, player_id), 0) + points
    owned = set(
        FantasySquad.objects.filter(round=fantasy_round).values_list("team_id", "player_id")
    )
    for team_id, player_id in sorted(owned | team_points.keys()):
        engine = team_points.get((team_id, player_id), 0)
        should = expected.get(player_id, 0)
        if engine != should:
            mismatches.append(PointsMismatch(player_id, team_id, engine, should))
    return mismatches


def match_problems(match: Match) -> list[str]:
    """Чего не хватает сыгранному матчу, чтобы очки по нему были честными."""
    problems: list[str] = []
    with_lineup = {row.team_id for row in match.lineups.all()}
    for team in (match.home_team, match.away_team):
        if team.pk not in with_lineup:
            problems.append(f"нет состава «{team.name_ru}»")

    if match.home_score is None or match.away_score is None:
        problems.append("счёт не заполнен")
        return problems
    # Отменённый по VAR гол табло может и учитывать, и нет: отмену ставит администратор, а
    # табло — источник, который поправит его позже или никогда (решение kickoff этапа 3
    # закрытого теста — табло не трогаем). Сходится с любым из двух счётов — не проблема;
    # иначе каждая отмена давала бы ложный алерт о неполном матче.
    home, away = _goals_in_events(match)
    score = (match.home_score, match.away_score)
    if score not in {(home, away), _goals_in_events(match, with_voided=True)}:
        problems.append(
            f"голов в событиях {home}:{away}, а счёт {match.home_score}:{match.away_score}"
        )
    return problems


def _expected_points(
    data: list[MatchData], rules: dict[str, object], positions: dict[int, str]
) -> dict[int, int]:
    """Очки тура по независимому счёту — тем же набором игроков, что пишет движок.

    Набор — вышедшие на поле вместе со всеми, у кого есть неотменённые награды: сыгравший
    без начислений обязан получить честный ноль (`PlayerRoundPoints`).
    """
    earned = live_points_by_player(round_points(data, rules, positions))
    return {player_id: earned.get(player_id, 0) for player_id in appeared_in(data) | earned.keys()}


def _goals_in_events(match: Match, *, with_voided: bool = False) -> tuple[int, int]:
    """Счёт матча, собранный из событий: голы и пенальти своей стороне, автогол — сопернику."""
    home = away = 0
    for event in match.events.all():
        if event.is_voided and not with_voided:
            continue
        if event.event_type in TYPES_SCORING:
            to_home = event.team_id == match.home_team_id
        elif event.event_type == TYPE_OWN_GOAL:
            # Автогол записан за команду автора — мяч засчитан сопернику.
            to_home = event.team_id == match.away_team_id
        else:
            continue
        if to_home:
            home += 1
        else:
            away += 1
    return home, away


def _audit_matches(matches: list[Match], result: FantasyAudit, seen: set[int]) -> None:
    for match in matches:
        # Матч может стоять в турах двух серий сразу (`FantasyRoundMatch` уникален по паре
        # «серия, матч»). Второй взгляд за проход засчитался бы вторым проходом подряд, и алерт
        # ушёл бы, не дождавшись подтверждения.
        if match.status != Match.Status.FINISHED or match.pk in seen:
            continue
        seen.add(match.pk)
        problems = match_problems(match)
        if problems:
            result.incomplete_matches.append(match.pk)
        if _confirmed(f"monitoring:match:{match.pk}", "; ".join(problems)):
            send_alert(
                SOURCE_FANTASY,
                AlertKind.MATCH_INCOMPLETE,
                f"{match.home_team.name_ru} — {match.away_team.name_ru}: " + "; ".join(problems),
                context={"match": match.pk, "round": match.round},
            )
            result.alerts += 1


def _confirmed(key: str, signature: str) -> bool:
    """Пора ли слать алерт: проблема та же, что на прошлом проходе, и о ней ещё не сообщали.

    Пустая подпись — проблем нет: состояние сбрасывается, чтобы вернувшаяся проблема снова
    дошла до чата.
    """
    if not signature:
        cache.delete(key)
        return False
    state: dict[str, str | None] = cache.get(key) or {}
    if state.get("alerted") == signature:
        return False
    if state.get("pending") == signature:
        cache.set(key, {"alerted": signature}, timeout=STATE_TIMEOUT_SEC)
        return True
    cache.set(
        key, {"pending": signature, "alerted": state.get("alerted")}, timeout=STATE_TIMEOUT_SEC
    )
    return False


def _signature(mismatches: list[PointsMismatch]) -> str:
    return ";".join(
        f"{item.player_id}/{item.team_id}/{item.engine}/{item.expected}" for item in mismatches
    )


def _alert_mismatches(fantasy_round: FantasyRound, mismatches: list[PointsMismatch]) -> None:
    names = {
        player.pk: player.full_name
        for player in Player.objects.filter(pk__in={item.player_id for item in mismatches})
    }
    lines = [
        f"{names.get(item.player_id, item.player_id)}"
        + (f", команда {item.team_id}" if item.team_id is not None else ", очки за тур")
        + f": движок {_shown(item.engine)}, расчёт {_shown(item.expected)}"
        for item in mismatches[:MESSAGE_LINES]
    ]
    if len(mismatches) > MESSAGE_LINES:
        lines.append(f"… и ещё {len(mismatches) - MESSAGE_LINES}")
    send_alert(
        SOURCE_FANTASY,
        AlertKind.POINTS_MISMATCH,
        f"{fantasy_round.series.name_ru}, тур {fantasy_round.round}: "
        f"расхождений {len(mismatches)}\n" + "\n".join(lines),
        context={"round": fantasy_round.pk},
    )


def _shown(value: int | None) -> str:
    return "нет строки" if value is None else str(value)
