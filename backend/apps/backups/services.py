"""Бэкапы Postgres (§7): снять, проверить восстановлением, следить за свежестью.

Бэкап — пара объектов в бакете: `daily/qfl-<UTC>.dump` и `daily/qfl-<UTC>.json` (манифест: числа
строк по таблицам и контрольная сумма). Манифест выгружается последним и служит отметкой
«бэкап полный»: дамп без манифеста — оборванная выгрузка, ротация его убирает.

Каждая точка входа сама шлёт алерт на провал и пробрасывает исключение дальше — задача Celery
обязана завершиться ошибкой, а не тонуть в логах (AC-2). Задачи, management-команды и тесты
зовут эти функции одинаково.
"""

import hashlib
import json
import logging
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import connections
from django.utils import timezone

from apps.backups.alerts import AlertKind, send_alert
from apps.backups.postgres import (
    BackupError,
    DatabaseParams,
    Runner,
    dump_database,
    restore_database,
    run_command,
    scratch_database,
)
from apps.backups.storage import BackupStorage, S3BackupStorage

logger = logging.getLogger(__name__)

PREFIX = "daily/"
STAMP_FORMAT = "%Y%m%dT%H%M%SZ"
DUMP_SUFFIX = ".dump"
MANIFEST_SUFFIX = ".json"
MANIFEST_VERSION = 1


@dataclass(frozen=True)
class StoredBackup:
    stamp: datetime
    dump_size: int
    complete: bool

    @property
    def dump_key(self) -> str:
        return backup_key(self.stamp, DUMP_SUFFIX)

    @property
    def manifest_key(self) -> str:
        return backup_key(self.stamp, MANIFEST_SUFFIX)


@dataclass(frozen=True)
class BackupResult:
    stamp: datetime
    dump_size: int
    tables: int
    rows: int
    deleted: list[datetime]


@dataclass(frozen=True)
class VerifyResult:
    stamp: datetime
    tables: int
    rows: int


def backup_key(stamp: datetime, suffix: str) -> str:
    return f"{PREFIX}qfl-{stamp.astimezone(UTC).strftime(STAMP_FORMAT)}{suffix}"


def list_backups(storage: BackupStorage) -> list[StoredBackup]:
    """Бэкапы в бакете, от новых к старым. Чужие ключи под префиксом пропускаются."""
    dumps: dict[datetime, int] = {}
    manifests: set[datetime] = set()
    for item in storage.list(PREFIX):
        name = item.key.removeprefix(f"{PREFIX}qfl-")
        for suffix in (DUMP_SUFFIX, MANIFEST_SUFFIX):
            if not name.endswith(suffix):
                continue
            try:
                stamp = datetime.strptime(name.removesuffix(suffix), STAMP_FORMAT)
            except ValueError:
                break
            stamp = stamp.replace(tzinfo=UTC)
            if suffix == DUMP_SUFFIX:
                dumps[stamp] = item.size
            else:
                manifests.add(stamp)
    stamps = sorted(dumps.keys() | manifests, reverse=True)
    return [
        StoredBackup(
            stamp=stamp,
            dump_size=dumps.get(stamp, 0),
            complete=stamp in dumps and stamp in manifests,
        )
        for stamp in stamps
    ]


def select_expired(stamps: Iterable[datetime], *, daily: int, weekly: int) -> set[datetime]:
    """Какие полные бэкапы ротация удаляет.

    Остаются `daily` самых свежих и, сверх них, последний дамп каждой из `weekly` предыдущих
    ISO-недель по Алматы (обычно — воскресный; если воскресный не снялся, неделю представляет
    ближайший к нему). Неделя, уже представленная суточными, второго «недельного» не получает —
    иначе 4 недельных на деле давали бы три недели истории. Самый свежий бэкап не удаляется
    никогда, какие бы числа ни стояли в настройках.
    """
    ordered = sorted(set(stamps), reverse=True)
    keep = set(ordered[: max(daily, 1)])
    weeks_kept = {_local_week(stamp) for stamp in keep}
    weekly_kept = 0
    for stamp in ordered[len(keep) :]:
        if weekly_kept >= weekly:
            break
        week = _local_week(stamp)
        if week in weeks_kept:
            continue
        weeks_kept.add(week)
        keep.add(stamp)
        weekly_kept += 1
    return set(ordered) - keep


def _local_week(stamp: datetime) -> tuple[int, int]:
    year, week, _ = timezone.localtime(stamp).isocalendar()
    return year, week


def create_backup(
    *,
    storage: BackupStorage | None = None,
    runner: Runner = run_command,
    now: datetime | None = None,
) -> BackupResult:
    """Снять дамп, выгрузить его с манифестом и прогнать ротацию (AC-1, AC-2, AC-5)."""
    stamp = (now or timezone.now()).replace(microsecond=0)
    try:
        store = storage or S3BackupStorage.from_settings()
        params = _database_params()
        with tempfile.TemporaryDirectory() as tmp:
            dump_path = Path(tmp) / "backup.dump"
            dumped = dump_database(params, dump_path, runner)
            dump_size = dump_path.stat().st_size
            if dump_size == 0:
                raise BackupError("pg_dump отработал, но файл дампа пуст")
            manifest = {
                "version": MANIFEST_VERSION,
                "created_at": stamp.isoformat(),
                "database": params.name,
                "server_version": dumped.server_version,
                "dump_size": dump_size,
                "dump_sha256": _sha256(dump_path),
                "row_counts": dumped.row_counts,
            }
            manifest_path = Path(tmp) / "backup.json"
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
            store.upload(dump_path, backup_key(stamp, DUMP_SUFFIX))
            store.upload(manifest_path, backup_key(stamp, MANIFEST_SUFFIX))
        try:
            deleted = _prune(store, current=stamp)
        except Exception as exc:
            raise BackupError(f"дамп выгружен, но ротация не удалась — {exc}") from exc
    except Exception as exc:
        send_alert(
            AlertKind.BACKUP_FAILED,
            f"{type(exc).__name__}: {exc}",
            context={"stamp": stamp.isoformat()},
        )
        raise
    result = BackupResult(
        stamp=stamp,
        dump_size=dump_size,
        tables=len(dumped.row_counts),
        rows=sum(dumped.row_counts.values()),
        deleted=deleted,
    )
    logger.info(
        "Бэкап %s: %s байт, таблиц %s, строк %s, удалено ротацией %s",
        backup_key(stamp, DUMP_SUFFIX),
        result.dump_size,
        result.tables,
        result.rows,
        len(deleted),
    )
    return result


def _prune(storage: BackupStorage, *, current: datetime) -> list[datetime]:
    backups = list_backups(storage)
    expired = select_expired(
        (backup.stamp for backup in backups if backup.complete),
        daily=settings.QFL_BACKUP_KEEP_DAILY,
        weekly=settings.QFL_BACKUP_KEEP_WEEKLY,
    )
    # Неполные пары (выгрузка оборвалась посреди) — мусор: бэкап снимается одной задачей раз в
    # сутки, и никакая другая выгрузка параллельно с этой не идёт.
    expired |= {b.stamp for b in backups if not b.complete and b.stamp != current}
    victims = sorted(expired)
    storage.delete(
        [
            key
            for stamp in victims
            for key in (backup_key(stamp, DUMP_SUFFIX), backup_key(stamp, MANIFEST_SUFFIX))
        ]
    )
    return victims


def verify_latest_backup(
    *,
    storage: BackupStorage | None = None,
    runner: Runner = run_command,
) -> VerifyResult:
    """Развернуть последний полный бэкап в отдельную базу и сверить с манифестом (AC-3)."""
    stamp: datetime | None = None
    try:
        store = storage or S3BackupStorage.from_settings()
        latest = next((b for b in list_backups(store) if b.complete), None)
        if latest is None:
            raise BackupError("в хранилище нет ни одного полного бэкапа")
        stamp = latest.stamp
        with tempfile.TemporaryDirectory() as tmp:
            dump_path = Path(tmp) / "backup.dump"
            manifest_path = Path(tmp) / "backup.json"
            store.download(latest.manifest_key, manifest_path)
            store.download(latest.dump_key, dump_path)
            manifest: dict[str, Any] = json.loads(manifest_path.read_text())
            if _sha256(dump_path) != manifest["dump_sha256"]:
                raise BackupError("контрольная сумма дампа не совпала с манифестом")
            with scratch_database(_database_params(), settings.QFL_BACKUP_RESTORE_DB) as target:
                restored = restore_database(target, dump_path, runner)
        expected: dict[str, int] = manifest["row_counts"]
        mismatches = _compare_counts(expected, restored)
        if mismatches:
            raise BackupError(
                "восстановленная база не совпала с манифестом: " + "; ".join(mismatches)
            )
    except Exception as exc:
        send_alert(
            AlertKind.RESTORE_FAILED,
            f"{type(exc).__name__}: {exc}",
            context={"stamp": stamp.isoformat() if stamp else "—"},
        )
        logger.error("Проверка восстановления FAIL: %s", exc)
        raise
    result = VerifyResult(stamp=stamp, tables=len(restored), rows=sum(restored.values()))
    logger.info(
        "Проверка восстановления OK: %s развёрнут, таблиц %s, строк %s — совпадает с манифестом",
        latest.dump_key,
        result.tables,
        result.rows,
    )
    return result


def _compare_counts(expected: dict[str, int], actual: dict[str, int]) -> list[str]:
    problems = [f"нет таблицы {table}" for table in sorted(expected.keys() - actual.keys())]
    problems += [f"лишняя таблица {table}" for table in sorted(actual.keys() - expected.keys())]
    problems += [
        f"{table}: {actual[table]} строк вместо {count}"
        for table, count in sorted(expected.items())
        if table in actual and actual[table] != count
    ]
    return problems


def check_freshness(
    *,
    storage: BackupStorage | None = None,
    now: datetime | None = None,
) -> StoredBackup | None:
    """Алерт, если последний полный бэкап старше порога (AC-4). Возвращает последний бэкап.

    Ловит то, о чём сам бэкап сообщить не может: воркер убит по памяти посреди `pg_dump`
    (SIGKILL — ни исключения, ни алерта), запись расписания выключена в админке.
    """
    moment = now or timezone.now()
    max_age = timedelta(hours=settings.QFL_BACKUP_STALE_HOURS)
    try:
        store = storage or S3BackupStorage.from_settings()
        latest = next((b for b in list_backups(store) if b.complete), None)
    except Exception as exc:
        # Недоступное хранилище — тоже «свежего бэкапа нет»: проверить его нечем.
        send_alert(AlertKind.BACKUP_STALE, f"хранилище не читается — {type(exc).__name__}: {exc}")
        raise
    if latest is None:
        send_alert(AlertKind.BACKUP_STALE, "в хранилище нет ни одного полного бэкапа")
    elif moment - latest.stamp > max_age:
        age_hours = int((moment - latest.stamp).total_seconds() // 3600)
        send_alert(
            AlertKind.BACKUP_STALE,
            f"последний полный бэкап снят {age_hours} ч назад "
            f"(порог {settings.QFL_BACKUP_STALE_HOURS} ч)",
            context={"stamp": latest.stamp.isoformat()},
        )
    return latest


def _database_params() -> DatabaseParams:
    # `connections`, а не `settings.DATABASES`: под тестами имя базы подменено на тестовую
    # именно здесь, и бэкап снимался бы с рабочей.
    return DatabaseParams.from_settings_dict(connections["default"].settings_dict)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()
