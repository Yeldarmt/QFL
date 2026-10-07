"""Задачи бэкапов (§7): суточный дамп, еженедельная проверка восстановления, контроль свежести.

Тонкий слой над `services`: алерты и проброс ошибок — там, потому что те же функции зовут
management-команды для ручного прогона на сервере.
"""

from typing import Any

from celery import shared_task

from apps.backups.services import check_freshness, create_backup, verify_latest_backup


@shared_task(name="backups.create_backup")
def create_backup_task() -> dict[str, Any]:
    result = create_backup()
    return {
        "stamp": result.stamp.isoformat(),
        "dump_size": result.dump_size,
        "tables": result.tables,
        "rows": result.rows,
        "deleted": [stamp.isoformat() for stamp in result.deleted],
    }


@shared_task(name="backups.verify_backup")
def verify_backup_task() -> dict[str, Any]:
    result = verify_latest_backup()
    return {"stamp": result.stamp.isoformat(), "tables": result.tables, "rows": result.rows}


@shared_task(name="backups.check_freshness")
def check_freshness_task() -> str | None:
    latest = check_freshness()
    return latest.stamp.isoformat() if latest else None
