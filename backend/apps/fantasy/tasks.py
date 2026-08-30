"""Задачи фэнтези: заморозка составов и пересчёт очков туров (§4.1, §4.3, §6.4).

Тонкий слой над `recalculation`: задача умеет только найти тур, вызвать пересчёт и
рассказать о результате. Логика в сервисе, а не здесь, потому что тот же пересчёт зовут
админка, management-команда и тесты, а Celery — лишь один из способов его запустить.

Ошибки не глушатся: пересчёт очков — то, ради чего продукт существует, и молча
пропущенный тур означает, что пользователь смотрит на устаревшие очки, не зная об этом.
"""

import logging
from typing import Any

from celery import shared_task

from apps.fantasy.models import FantasyRound
from apps.fantasy.recalculation import recalculate_active_rounds, recalculate_round
from apps.fantasy.schedule import lock_due_rounds

logger = logging.getLogger(__name__)


@shared_task(name="fantasy.recalculate_round_points")
def recalculate_round_points(round_id: int) -> dict[str, Any]:
    """Пересчитать очки одного тура серии (§4.3).

    Идемпотентна: результат — функция от событий матчей и составов, поэтому повторный
    запуск на тех же данных даёт то же самое.
    """
    fantasy_round = FantasyRound.objects.select_related("series").get(pk=round_id)
    result = recalculate_round(fantasy_round)
    logger.info(
        "Пересчёт тура %s: статус %s, начислений %s, автозамен %s, изменились очки у %s команд%s",
        round_id,
        result.status,
        result.entries,
        result.substitutions,
        len(result.changed),
        " (тур зафиксирован, пропущен)" if result.skipped else "",
    )
    return {
        "round": round_id,
        "status": result.status,
        "entries": result.entries,
        "substitutions": result.substitutions,
        "changed": result.changed,
        "skipped": result.skipped,
    }


@shared_task(name="fantasy.recalculate_active_rounds")
def recalculate_active_rounds_task() -> dict[str, int]:
    """Пересчитать все незафиксированные туры — регулярный проход по расписанию.

    Ходит по всем турам, а не только по идущим: очки меняет не только живой матч, но и
    поздняя правка состава у источника или отмена события по VAR через сутки после
    свистка. Тур, который уже не изменится, администратор закрывает статусом `final`, и
    выборка перестаёт его брать.
    """
    results = recalculate_active_rounds()
    changed = [round_id for round_id, result in results.items() if result.changed]
    logger.info(
        "Пересчёт активных туров: %s туров, очки изменились в %s", len(results), len(changed)
    )
    return {"rounds": len(results), "rounds_with_changes": len(changed)}


@shared_task(name="fantasy.lock_fantasy_round")
def lock_fantasy_round() -> dict[str, int]:
    """Заморозить составы туров, чей дедлайн наступил (§4.1, §6.4).

    Раз в минуту, а не по таймеру на каждый тур: отложенная задача переживает перезапуск
    воркера хуже, чем регулярный проход, а минута — та точность, которую §4.1 и обещает
    («за 60 минут до старта»). Пропущенный запуск ничего не ломает: следующий закроет тур
    по тому же дедлайну, а правку состава между делом не пропустит `FantasyRound.assert_open`
    — она смотрит не только на статус, но и на время, поэтому окно между наступившим
    дедлайном и запуском задачи для правок закрыто.
    """
    locks = lock_due_rounds()
    locked = [lock for lock in locks if lock.locked]
    carried = sum(lock.carried_over for lock in locked)
    if locked:
        logger.info(
            "Заморожено туров: %s, перенесено составов: %s (%s)",
            len(locked),
            carried,
            ", ".join(f"тур {lock.round_id} по {lock.deadline_at:%d.%m %H:%M}" for lock in locked),
        )
    return {"checked": len(locks), "locked": len(locked), "carried_over": carried}
