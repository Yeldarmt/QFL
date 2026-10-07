"""Задачи мониторинга (§7): зонд задержки очереди и проверка данных фэнтези.

Тонкий слой над `queue` и `fantasy_audit`: логика и алерты — там, чтобы проверку данных можно
было прогнать и руками (`manage.py shell`), и тестом, без воркера.
"""

import logging
from typing import Any

from celery import Task, shared_task

from apps.monitoring.fantasy_audit import audit_fantasy_data
from apps.monitoring.queue import check_queue_lag
from config.celery import SENT_AT_HEADER

logger = logging.getLogger(__name__)


# Результат зонда никому не нужен в бэкенде результатов: число и так в логе воркера, а
# раз в минуту оно копилось бы в Redis до истечения срока хранения.
@shared_task(name="monitoring.probe_queue_lag", bind=True, ignore_result=True)
def probe_queue_lag(self: Task) -> float | None:
    """Сколько этот зонд ждал воркера — в секундах.

    Без заголовка (задачу поставили в обход `config/celery.py`, например старым процессом beat
    до деплоя) мерить не от чего: это предупреждение в лог, а не алерт о задержке.
    """
    sent_at = self.request.get(SENT_AT_HEADER)
    if sent_at is None:
        logger.warning("Зонд очереди без заголовка %s — задержка не измерена", SENT_AT_HEADER)
        return None
    return check_queue_lag(float(sent_at)).seconds


@shared_task(name="monitoring.audit_fantasy_data")
def audit_fantasy_data_task() -> dict[str, Any]:
    result = audit_fantasy_data()
    logger.info(
        "Сверка фэнтези: туров проверено %s, пропущено %s, с расхождениями %s, "
        "неполных матчей %s, алертов %s",
        result.rounds_checked,
        result.rounds_skipped,
        result.mismatched_rounds,
        result.incomplete_matches,
        result.alerts,
    )
    return {
        "rounds_checked": result.rounds_checked,
        "rounds_skipped": result.rounds_skipped,
        "mismatched_rounds": result.mismatched_rounds,
        "incomplete_matches": result.incomplete_matches,
        "alerts": result.alerts,
    }
