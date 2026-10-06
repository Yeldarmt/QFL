"""Задержка очереди задач Celery (§7: «алерт на задержку Celery-очереди»).

Меряется ожидание самой задачи, а не длина очереди. Длина ничего не говорит без скорости
разбора: сто коротких задач ingest разбираются за секунды, одна проверка восстановления бэкапа
занимает процесс воркера на минуты. Пользователю важно другое — сколько ждёт пересчёт очков,
— и ровно это показывает зонд: beat ставит его раз в минуту, `config/celery.py` пишет в
заголовок время постановки, а воркер, взяв зонд, сравнивает его с часами.

Ограничение принято на kickoff: зонд стоит в той же очереди, поэтому наглухо забитая очередь
даёт алерт, только когда до зонда дойдёт черёд — зато с точной цифрой. Мёртвый воркер зонд не
видит вовсе — это вне этапа (STAGES.md, «Не включено в план»).

Повтор не чаще `QFL_QUEUE_LAG_REPEAT_MINUTES`: пока задержка держится, зонд срабатывает
каждую минуту, и без паузы чат получал бы алерт ежеминутно, а Telegram отвечал бы 429.
"""

import time
from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache

from apps.monitoring.alerts import SOURCE_QUEUE, AlertKind, send_alert

# Два ключа, а не один: время последнего алерта и открытость инцидента живут разной жизнью.
# Сбрасывай паузу повтора вместе с закрытием инцидента — и задержка у самого порога (121 с,
# потом 119, потом снова 121) давала бы пару «отстаёт / восстановилась» каждую минуту. Пауза
# поэтому переживает восстановление, а «восстановилась» шлётся только после алерта, который
# реально ушёл. Без срока жизни: инцидент длиннее любого TTL не должен закрываться молча.
ALERTED_AT_KEY = "monitoring:queue_lag:alerted_at"
INCIDENT_OPEN_KEY = "monitoring:queue_lag:open"


@dataclass(frozen=True, slots=True)
class QueueLag:
    """Что увидел зонд: задержка в секундах и что он об этом сообщил."""

    seconds: float
    alerted: bool = False
    recovered: bool = False


def check_queue_lag(sent_at: float, now: float | None = None) -> QueueLag:
    """Сравнить время постановки зонда с текущим и при необходимости поднять тревогу."""
    moment = time.time() if now is None else now
    lag = max(moment - sent_at, 0.0)
    alerted_at: float | None = cache.get(ALERTED_AT_KEY)

    if lag > settings.QFL_QUEUE_LAG_THRESHOLD_SEC:
        repeat = settings.QFL_QUEUE_LAG_REPEAT_MINUTES * 60
        if alerted_at is not None and moment - alerted_at < repeat:
            return QueueLag(seconds=lag)
        send_alert(
            SOURCE_QUEUE,
            AlertKind.QUEUE_LAG,
            f"задача ждала воркера {lag:.0f} с — порог {settings.QFL_QUEUE_LAG_THRESHOLD_SEC} с",
            context={"lag_sec": round(lag)},
        )
        cache.set(ALERTED_AT_KEY, moment, timeout=None)
        cache.set(INCIDENT_OPEN_KEY, True, timeout=None)
        return QueueLag(seconds=lag, alerted=True)

    if not cache.get(INCIDENT_OPEN_KEY):
        return QueueLag(seconds=lag)
    send_alert(
        SOURCE_QUEUE,
        AlertKind.QUEUE_RECOVERED,
        f"задача ждала воркера {lag:.0f} с — снова ниже порога",
        context={"lag_sec": round(lag)},
    )
    cache.delete(INCIDENT_OPEN_KEY)
    return QueueLag(seconds=lag, recovered=True)
