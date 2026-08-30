"""Пересчёт очков тура: начисления, итог команды, жизненный цикл статусов (§4.3).

§4.3 называет эту часть самой важной технически, и требование к ней ровно одно:
**повторный запуск на тех же данных даёт тот же результат**. Здесь это обеспечено
конструкцией, а не аккуратностью — пересчёт целиком является функцией от данных матчей и
составов. Ничего «накопленного» между запусками нет: начисления тура удаляются и
считаются заново, включая начисления за отменённые после VAR события (`Award.is_voided`),
поэтому третий запуск не может отличаться от первого.

Статус тура выводится из матчей, а не хранится как результат последовательности событий:
`live → provisional`, а `final` ставит только администратор. Вывод из данных переживает
пропущенный запуск задачи и перезапуск воркера, накопление статуса переходами — нет.
"""

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from apps.fantasy.models import (
    FantasyPointsEntry,
    FantasyRound,
    FantasyRoundScore,
)
from apps.fantasy.scoring import award_round_points
from apps.matches.models import Match

# Матч, после которого в туре уже нечего ждать.
TERMINAL_MATCH_STATUSES = (Match.Status.FINISHED, Match.Status.TECHNICAL_DEFEAT)


def postponed_gap() -> timedelta:
    """Через сколько несыгранный матч перестаёт держать тур живым.

    Статуса «перенесён» в данных нет: источник отдаёт перенос обычным `scheduled` с
    далёкой датой (тур 14 сезона-2026 — семь матчей сыграно, восьмой назначен на 14
    октября). Поэтому перенос отличается от «матч будет завтра» не статусом, а разрывом в
    календаре, и порог взят из распределения: у 18 туров из 30 максимальный разрыв внутри
    тура не больше трёх дней, у остальных десяти — от 19 дней и выше. Между тремя и
    девятнадцатью нет ни одного тура, так что порог стоит в середине пустого зазора.

    Настройкой, а не константой: зазор — свойство календаря лиги, а не кода, и в сезоне с
    другим расписанием он поедет.
    """
    return timedelta(days=settings.QFL_FANTASY_POSTPONED_GAP_DAYS)


@dataclass(frozen=True, slots=True)
class RoundRecalculation:
    """Что пересчёт сделал с туром.

    `changed` — команды, у которых итог за тур изменился, и на сколько. Возвращается,
    чтобы корректирующий пуш (§4.3) неделя 7 подключила к готовому результату, а не
    вычисляла разницу второй раз своим кодом.
    """

    status: str
    entries: int
    changed: dict[int, int] = field(default_factory=dict)
    skipped: bool = False


@transaction.atomic
def recalculate_round(fantasy_round: FantasyRound) -> RoundRecalculation:
    """Пересчитать начисления, итоги и статус одного тура.

    Зафиксированный тур не трогается вовсе: `final` означает, что очки закрыты
    администратором (§4.3), и поздний правочный ответ источника не должен переписать то,
    на чём уже построена таблица лиги.

    Тур читается под блокировкой: проверка статуса и запись начислений обязаны быть одним
    решением. Иначе администратор, фиксирующий тур ровно между ними, получил бы `final` и
    дописанные поверх начисления — то есть ровно то, от чего фиксация защищает.
    """
    locked = FantasyRound.objects.select_for_update().get(pk=fantasy_round.pk)
    if locked.status == FantasyRound.Status.FINAL:
        return RoundRecalculation(
            status=locked.status,
            entries=FantasyPointsEntry.objects.filter(round=locked).count(),
            skipped=True,
        )

    before = _totals(locked)
    entries = award_round_points(locked)
    after = _write_scores(locked)
    status = _apply_status(locked)

    changed = {
        team_id: after.get(team_id, 0) - before.get(team_id, 0)
        for team_id in before.keys() | after.keys()
        if after.get(team_id, 0) != before.get(team_id, 0)
    }
    return RoundRecalculation(status=status, entries=entries, changed=changed)


def recalculate_active_rounds() -> dict[int, RoundRecalculation]:
    """Пересчитать все туры, которые ещё могут измениться.

    Зафиксированные пропускаются выборкой, а не проверкой внутри: у серии из тридцати
    туров закрытых больше, чем открытых, и читать их начисления ради того, чтобы ничего с
    ними не сделать, — лишний проход по самой большой таблице фэнтези.
    """
    rounds = FantasyRound.objects.exclude(status=FantasyRound.Status.FINAL).order_by(
        "series", "round"
    )
    return {fantasy_round.pk: recalculate_round(fantasy_round) for fantasy_round in rounds}


def _totals(fantasy_round: FantasyRound) -> dict[int, int]:
    """Текущие итоги команд за тур — то, с чем сравнивается результат пересчёта."""
    return {
        score.team_id: score.total
        for score in FantasyRoundScore.objects.filter(round=fantasy_round)
    }


def _write_scores(fantasy_round: FantasyRound) -> dict[int, int]:
    """Записать итог каждой команды за тур и вернуть его.

    Итог — сумма неотменённых начислений стартового состава. Скамейка в него не входит,
    хотя начисления ей пишутся: её очки понадобятся автозамене (этап 4), а до тех пор
    игрок, просидевший тур на скамейке, команде очков не приносит. Капитан (×2) и штраф за
    трансферы лягут поверх этой же строки на этапах 4 и 5: `points` останется тем, что
    заработали игроки, `total` станет тем, что видит пользователь.

    Строки команд, у которых начислений не осталось, удаляются: команда без единого очка
    и команда, чей состав распался, — разные вещи, и нулевая строка, оставшаяся от
    прошлого запуска, соврала бы про первую.
    """
    points = _starter_points(fantasy_round)
    # Массовый апсерт, а не `update_or_create` в цикле: там выходило два запроса на каждую
    # команду тура, и регулярный пересчёт всех незафиксированных туров раз в пять минут
    # упирался бы в тысячи запросов на тик. Весь остальной пересчёт держится в единицах
    # запросов независимо от размера тура, и эта строка была единственным местом, где цена
    # росла линейно по числу игроков.
    FantasyRoundScore.objects.bulk_create(
        [
            FantasyRoundScore(team_id=team_id, round=fantasy_round, points=value, total=value)
            for team_id, value in points.items()
        ],
        update_conflicts=True,
        unique_fields=["team", "round"],
        update_fields=["points", "total", "updated_at"],
    )
    FantasyRoundScore.objects.filter(round=fantasy_round).exclude(
        team_id__in=points.keys()
    ).delete()
    return points


def _starter_points(fantasy_round: FantasyRound) -> dict[int, int]:
    """Очки стартовых составов тура одним запросом.

    Условия соединения стоят в одном `filter`, а не в нескольких подряд: на связи «многие»
    каждый следующий `filter` заводит собственное соединение, и «начисление принадлежит
    игроку, который в этой же команде вышел в старте» превратилось бы в «в команде есть
    хоть какой-нибудь стартовый игрок». Разница видна только на данных, где состав шире
    старта, то есть всегда.
    """
    rows = (
        FantasyPointsEntry.objects.filter(
            round=fantasy_round,
            is_voided=False,
            team__squads__round=fantasy_round,
            team__squads__is_starter=True,
            team__squads__player=F("player"),
        )
        .values("team_id")
        .annotate(total=Sum("points"))
    )
    return {int(row["team_id"]): int(row["total"] or 0) for row in rows}


def _apply_status(fantasy_round: FantasyRound) -> str:
    """Записать выведенный из матчей статус тура, если он изменился."""
    status = derive_status(fantasy_round)
    if status != fantasy_round.status:
        fantasy_round.status = status
        fantasy_round.save(update_fields=["status", "updated_at"])
    return status


def derive_status(fantasy_round: FantasyRound, now: datetime | None = None) -> str:
    """Статус тура по состоянию его матчей (§4.3).

    Правила, по порядку:

    1. Идёт хотя бы один матч — тур `live`.
    2. Не сыграно ещё ничего — статус не наш: до первого матча туром распоряжаются
       дедлайн и заморозка состава (этап 4), и пересчёту нечего сообщать.
    3. Остался несыгранный матч, который начинается в пределах `postponed_gap()`, — тур
       ещё `live`: воскресный матч не должен на ночь превращать субботние очки в
       «предварительные», а потом обратно.
    4. Иначе `provisional`. Матч, назначенный через два месяца, тур не держит: очки за
       сыгранное показываются сразу, а перенос доначислит их позже (решение kickoff
       этапа 3). `final` из данных не выводится никогда — его ставит человек.
    """
    moment = timezone.now() if now is None else now
    statuses = Match.objects.filter(fantasy_rounds__round=fantasy_round).values_list(
        "status", "kickoff_at"
    )
    rows = list(statuses)

    if any(status in Match.LIVE_STATUSES for status, _ in rows):
        return FantasyRound.Status.LIVE
    if not any(status in TERMINAL_MATCH_STATUSES for status, _ in rows):
        return fantasy_round.status

    soon = moment + postponed_gap()
    # Матч без даты начала тур не держит: пустой `kickoff_at` у источника означает ровно
    # то же, что дата через два месяца, — когда его сыграют, неизвестно, и ждать его
    # незачем. Сыграет — пересчёт доначислит очки и вернёт тур в `provisional` снова.
    waiting = [
        kickoff_at
        for status, kickoff_at in rows
        if status == Match.Status.SCHEDULED and kickoff_at is not None and kickoff_at <= soon
    ]
    return FantasyRound.Status.LIVE if waiting else FantasyRound.Status.PROVISIONAL
