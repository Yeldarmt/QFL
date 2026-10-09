import os
import sys
import time
from typing import Any

from celery import Celery
from celery.signals import beat_init, before_task_publish, worker_init

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("qfl")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Заголовок с моментом постановки задачи в очередь. Celery сам его не пишет, а без него задержку
# очереди не измерить: зонд `monitoring.probe_queue_lag` сравнивает его со временем, когда воркер
# наконец взял задачу (§7, этап 4 недели 13). Unix-время, а не ISO-строка: сравнивается числом.
SENT_AT_HEADER = "qfl_sent_at"


@before_task_publish.connect
def stamp_sent_at(headers: dict[str, Any] | None = None, **_: Any) -> None:
    """Поставить время отправки в заголовок каждой задачи.

    Здесь, а не в приложении `monitoring`: сигнал обязан быть подключён в каждом процессе,
    который публикует задачи, — в beat прежде всего, — а этот модуль импортирует каждый из них.
    `setdefault` — чтобы повторная публикация (ретрай) не стирала исходное время.
    """
    if headers is not None:
        headers.setdefault(SENT_AT_HEADER, time.time())


@worker_init.connect
@beat_init.connect
def refuse_conflicting_stand_config(**_: Any) -> None:
    """Worker и beat с env, противоречащим стенду, не стартуют (AC-6.5).

    Именно они пишут в базу задачами ingest; web мог бы подняться правильно, а beat со старым
    env — всё равно отправить ложный пуш.

    `SystemExit`, а не исключение гарда как есть: `Signal.send` celery ловит `Exception` из
    обработчиков и только пишет его в лог — процесс стартовал бы как ни в чём не бывало.
    """
    from apps.providers.replay_stand import stand_config_conflict

    conflict = stand_config_conflict()
    if conflict is not None:
        print(f"ImproperlyConfigured: {conflict}", file=sys.stderr)
        raise SystemExit(1)
