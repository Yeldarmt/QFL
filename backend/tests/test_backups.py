"""Бэкапы Postgres (§7, неделя 13 этап 3): дамп, проверка восстановления, ротация, свежесть.

Дамп и восстановление проверяются настоящими `pg_dump`/`pg_restore` против тестовой базы, а не
подменой команд: обещание этапа — «из бэкапа реально поднимается рабочая БД», и проверка,
которая не разворачивает ни одного дампа, этого обещания не проверяет. Подменено только
S3-хранилище (словарь в памяти) — его round-trip проверен живьём на SeaweedFS этапа 1.
"""

import json
import shutil
import subprocess
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.db import connection
from django_celery_beat.models import PeriodicTask
from pytest_django.fixtures import SettingsWrapper

from apps.backups import services
from apps.backups.alerts import AlertKind
from apps.backups.postgres import BackupError, DatabaseParams, run_command, scratch_database
from apps.backups.services import (
    MANIFEST_SUFFIX,
    backup_key,
    check_freshness,
    create_backup,
    list_backups,
    select_expired,
    verify_latest_backup,
)
from apps.backups.storage import S3BackupStorage, StoredObject
from apps.catalog.models import Team
from config.settings import base as base_settings
from tests.test_accounts_sms_provider import _reimport_production_settings

ALMATY = ZoneInfo("Asia/Almaty")
RESTORE_DB = "test_qfl_restore_check"

requires_pg_client = pytest.mark.skipif(
    shutil.which("pg_dump") is None or shutil.which("pg_restore") is None,
    reason="нет pg_dump/pg_restore 16 — они есть в образе backend и ставятся в CI",
)


class MemoryStorage:
    """Бакет в памяти с тем же протоколом, что `S3BackupStorage`."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.fail_upload = False

    def upload(self, path: Path, key: str) -> None:
        if self.fail_upload:
            raise OSError("хранилище недоступно")
        self.objects[key] = path.read_bytes()

    def download(self, key: str, path: Path) -> None:
        path.write_bytes(self.objects[key])

    def list(self, prefix: str) -> list[StoredObject]:
        return [
            StoredObject(key=key, size=len(data))
            for key, data in self.objects.items()
            if key.startswith(prefix)
        ]

    def delete(self, keys: Sequence[str]) -> None:
        for key in keys:
            self.objects.pop(key, None)

    def put_pair(self, stamp: datetime, *, complete: bool = True) -> None:
        self.objects[backup_key(stamp, ".dump")] = b"dump"
        if complete:
            self.objects[backup_key(stamp, MANIFEST_SUFFIX)] = b"{}"


@pytest.fixture
def alerts(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    sent: list[tuple[str, str]] = []

    def record(kind: str, message: str, *, context: dict[str, object] | None = None) -> bool:
        sent.append((kind, message))
        return True

    monkeypatch.setattr(services, "send_alert", record)
    return sent


@pytest.fixture
def backup_settings(settings: SettingsWrapper) -> SettingsWrapper:
    settings.QFL_BACKUP_RESTORE_DB = RESTORE_DB
    settings.QFL_BACKUP_KEEP_DAILY = 7
    settings.QFL_BACKUP_KEEP_WEEKLY = 4
    settings.QFL_BACKUP_STALE_HOURS = 26
    return settings


def _database_exists(name: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", [name])
        return cursor.fetchone() is not None


def _daily_at_four(last: datetime, days: int) -> list[datetime]:
    """`days` суточных бэкапов в 04:00 по Алматы, последний — `last`."""
    return [last - timedelta(days=offset) for offset in range(days)]


# --- Ротация (AC-5) -----------------------------------------------------------------------


def test_rotation_keeps_everything_while_under_the_daily_limit() -> None:
    stamps = _daily_at_four(datetime(2026, 10, 6, 4, tzinfo=ALMATY), 5)

    assert select_expired(stamps, daily=7, weekly=4) == set()


def test_rotation_keeps_seven_daily_and_the_sunday_of_four_previous_weeks() -> None:
    # 6 октября 2026 — вторник; 60 дней подряд, по бэкапу в сутки.
    stamps = _daily_at_four(datetime(2026, 10, 6, 4, tzinfo=ALMATY), 60)

    kept = sorted(set(stamps) - select_expired(stamps, daily=7, weekly=4), reverse=True)

    assert kept[:7] == stamps[:7]  # 30 сентября … 6 октября
    weekly = kept[7:]
    # 30 сентября — среда: неделя с 28 сентября уже представлена суточными, поэтому недельные
    # начинаются с воскресенья 27 сентября и не дублируют её.
    assert [stamp.date().isoformat() for stamp in weekly] == [
        "2026-09-27",
        "2026-09-20",
        "2026-09-13",
        "2026-09-06",
    ]
    assert all(stamp.weekday() == 6 for stamp in weekly)


def test_rotation_falls_back_to_the_latest_dump_of_a_week_without_sunday() -> None:
    stamps = _daily_at_four(datetime(2026, 10, 6, 4, tzinfo=ALMATY), 60)
    missing_sunday = datetime(2026, 9, 20, 4, tzinfo=ALMATY)
    stamps.remove(missing_sunday)

    kept = set(stamps) - select_expired(stamps, daily=7, weekly=4)

    assert datetime(2026, 9, 19, 4, tzinfo=ALMATY) in kept  # суббота той же недели


def test_rotation_never_deletes_the_latest_backup() -> None:
    stamps = _daily_at_four(datetime(2026, 10, 6, 4, tzinfo=ALMATY), 3)

    assert select_expired(stamps, daily=0, weekly=0) == set(stamps[1:])


def test_weeks_are_counted_in_almaty_time_not_utc() -> None:
    # Воскресенье 04:00 по Алматы — это суббота 23:00 UTC; неделя обязана считаться местной.
    sunday = datetime(2026, 9, 27, 4, tzinfo=ALMATY)
    monday = datetime(2026, 9, 28, 4, tzinfo=ALMATY)

    assert select_expired([monday, sunday], daily=1, weekly=1) == set()


# --- Бэкап (AC-1, AC-2) -------------------------------------------------------------------


@requires_pg_client
@pytest.mark.django_db(transaction=True)
def test_backup_uploads_a_dump_and_its_manifest(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    Team.objects.create(name_kk="Қайрат", name_ru="Кайрат", name_en="Kairat", city="Алматы")
    storage = MemoryStorage()
    stamp = datetime(2026, 10, 6, 4, tzinfo=ALMATY)

    result = create_backup(storage=storage, now=stamp)

    dump_key = "daily/qfl-20261005T230000Z.dump"
    manifest_key = "daily/qfl-20261005T230000Z.json"
    assert set(storage.objects) == {dump_key, manifest_key}
    assert storage.objects[dump_key].startswith(b"PGDMP")  # формат custom
    manifest = json.loads(storage.objects[manifest_key])
    assert manifest["row_counts"]["catalog_team"] == 1
    assert manifest["dump_size"] == len(storage.objects[dump_key]) == result.dump_size
    assert result.tables == len(manifest["row_counts"])
    assert alerts == []


@requires_pg_client
@pytest.mark.django_db(transaction=True)
def test_rows_written_while_dumping_are_neither_in_the_dump_nor_in_the_manifest(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    """Счёт и дамп — один снапшот: запись между ними не попадает ни туда, ни туда.

    Без `--snapshot` и REPEATABLE READ строка, вставленная после подсчёта, оказалась бы в дампе,
    но не в манифесте, и честная база провалила бы проверку восстановления.
    """
    Team.objects.create(name_kk="Тобыл", name_ru="Тобол", name_en="Tobol", city="Костанай")

    def pg_dump_after_a_concurrent_write(args: list[str], env: dict[str, str]) -> None:
        # Коммит идёт отдельным соединением Django — транзакция бэкапа его не видит.
        Team.objects.create(name_kk="Елімай", name_ru="Елимай", name_en="Yelimay", city="Семей")
        run_command(args, env)

    storage = MemoryStorage()
    backup = create_backup(storage=storage, runner=pg_dump_after_a_concurrent_write)

    manifest = json.loads(storage.objects[backup_key(backup.stamp, MANIFEST_SUFFIX)])
    assert manifest["row_counts"]["catalog_team"] == 1
    assert Team.objects.count() == 2
    verify_latest_backup(storage=storage)  # восстановленная база — тоже одна команда
    assert alerts == []


@pytest.mark.django_db
def test_failed_pg_dump_alerts_and_fails_the_task(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    storage = MemoryStorage()

    def broken_pg_dump(args: list[str], env: dict[str, str]) -> None:
        raise BackupError("pg_dump завершился с кодом 1: connection refused")

    with pytest.raises(BackupError):
        create_backup(storage=storage, runner=broken_pg_dump)

    assert [kind for kind, _ in alerts] == [AlertKind.BACKUP_FAILED]
    assert "connection refused" in alerts[0][1]
    assert storage.objects == {}


@pytest.mark.django_db
def test_empty_dump_file_is_a_failure_not_a_backup(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    def silent_pg_dump(args: list[str], env: dict[str, str]) -> None:
        Path(next(a for a in args if a.startswith("--file=")).removeprefix("--file=")).touch()

    with pytest.raises(BackupError, match="пуст"):
        create_backup(storage=MemoryStorage(), runner=silent_pg_dump)

    assert [kind for kind, _ in alerts] == [AlertKind.BACKUP_FAILED]


@requires_pg_client
@pytest.mark.django_db
def test_failed_upload_alerts_and_fails_the_task(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    storage = MemoryStorage()
    storage.fail_upload = True

    with pytest.raises(OSError):
        create_backup(storage=storage)

    assert [kind for kind, _ in alerts] == [AlertKind.BACKUP_FAILED]


@requires_pg_client
@pytest.mark.django_db
def test_backup_runs_rotation_and_drops_broken_uploads(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    now = datetime(2026, 10, 6, 4, tzinfo=ALMATY)
    storage = MemoryStorage()
    for stamp in _daily_at_four(now - timedelta(days=1), 59):
        storage.put_pair(stamp)
    broken = now - timedelta(hours=1)
    storage.put_pair(broken, complete=False)

    result = create_backup(storage=storage, now=now)

    remaining = list_backups(storage)
    assert all(backup.complete for backup in remaining)
    assert len(remaining) == 7 + 4
    assert remaining[0].stamp == now
    assert broken in result.deleted


@requires_pg_client
@pytest.mark.django_db
def test_failed_rotation_after_upload_is_reported_as_such(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    storage = MemoryStorage()

    def refuse_delete(keys: Sequence[str]) -> None:
        raise OSError("отказано в доступе")

    storage.delete = refuse_delete  # type: ignore[method-assign]

    with pytest.raises(BackupError, match="дамп выгружен, но ротация не удалась"):
        create_backup(storage=storage)

    assert [kind for kind, _ in alerts] == [AlertKind.BACKUP_FAILED]
    assert len(list_backups(storage)) == 1  # сам бэкап при этом на месте


def test_partial_delete_refusal_is_not_silent() -> None:
    """S3 отвечает 200 и на частичный отказ — ошибки в теле ответа обязаны всплыть."""
    storage = S3BackupStorage("http://seaweedfs:8333", "key", "secret", "qfl-backups")

    class RefusingClient:
        def delete_objects(self, **kwargs: object) -> dict[str, object]:
            return {"Errors": [{"Key": "daily/qfl-x.dump", "Code": "AccessDenied"}]}

    storage._client = RefusingClient()

    with pytest.raises(BackupError, match="daily/qfl-x.dump: AccessDenied"):
        storage.delete(["daily/qfl-x.dump"])


def test_run_command_reports_exit_code_and_stderr() -> None:
    with pytest.raises(BackupError, match=r"sh завершился с кодом 3: boom"):
        run_command(["sh", "-c", "echo boom >&2; exit 3"], {})


# --- Проверка восстановления (AC-3) -------------------------------------------------------


@requires_pg_client
@pytest.mark.django_db(transaction=True)
def test_restore_check_brings_the_dump_up_in_a_separate_database(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    Team.objects.create(name_kk="Астана", name_ru="Астана", name_en="Astana", city="Алматы")
    storage = MemoryStorage()
    backup = create_backup(storage=storage)

    result = verify_latest_backup(storage=storage)

    assert result.stamp == backup.stamp
    assert result.tables == backup.tables
    assert result.rows == backup.rows
    assert not _database_exists(RESTORE_DB)
    assert alerts == []


@requires_pg_client
@pytest.mark.django_db(transaction=True)
def test_restore_check_fails_loudly_when_counts_differ_from_the_manifest(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    Team.objects.create(name_kk="Ордабасы", name_ru="Ордабасы", name_en="Ordabasy", city="Алматы")
    storage = MemoryStorage()
    backup = create_backup(storage=storage)
    manifest_key = backup_key(backup.stamp, MANIFEST_SUFFIX)
    manifest = json.loads(storage.objects[manifest_key])
    manifest["row_counts"]["catalog_team"] = 2
    storage.objects[manifest_key] = json.dumps(manifest).encode()

    with pytest.raises(BackupError, match="catalog_team: 1 строк вместо 2"):
        verify_latest_backup(storage=storage)

    assert [kind for kind, _ in alerts] == [AlertKind.RESTORE_FAILED]
    assert not _database_exists(RESTORE_DB)


@requires_pg_client
@pytest.mark.django_db(transaction=True)
def test_restore_check_rejects_a_corrupted_dump(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    storage = MemoryStorage()
    backup = create_backup(storage=storage)
    storage.objects[backup_key(backup.stamp, ".dump")] += b"\x00"

    with pytest.raises(BackupError, match="контрольная сумма"):
        verify_latest_backup(storage=storage)

    assert [kind for kind, _ in alerts] == [AlertKind.RESTORE_FAILED]


@pytest.mark.django_db
def test_restore_check_without_any_backup_is_a_failure(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    storage = MemoryStorage()
    storage.put_pair(datetime(2026, 10, 6, tzinfo=UTC), complete=False)

    with pytest.raises(BackupError, match="ни одного полного"):
        verify_latest_backup(storage=storage)

    assert [kind for kind, _ in alerts] == [AlertKind.RESTORE_FAILED]


def test_restore_database_cannot_be_the_working_one() -> None:
    params = DatabaseParams(host="h", port="5432", name="qfl", user="u", password="p")

    with pytest.raises(BackupError, match="совпадает с рабочей"), scratch_database(params, "qfl"):
        pass


# --- Свежесть (AC-4) ----------------------------------------------------------------------


def test_fresh_backup_raises_no_alert(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    now = datetime(2026, 10, 6, 10, tzinfo=ALMATY)
    storage = MemoryStorage()
    storage.put_pair(now - timedelta(hours=6))

    check_freshness(storage=storage, now=now)

    assert alerts == []


def test_stale_backup_raises_an_alert(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    now = datetime(2026, 10, 6, 10, tzinfo=ALMATY)
    storage = MemoryStorage()
    storage.put_pair(now - timedelta(hours=27))
    # Свежий, но оборванный дамп свежестью не считается.
    storage.put_pair(now - timedelta(hours=1), complete=False)

    check_freshness(storage=storage, now=now)

    assert [kind for kind, _ in alerts] == [AlertKind.BACKUP_STALE]
    assert "27 ч назад" in alerts[0][1]


def test_no_backups_at_all_raises_an_alert(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    check_freshness(storage=MemoryStorage(), now=datetime(2026, 10, 6, tzinfo=UTC))

    assert [kind for kind, _ in alerts] == [AlertKind.BACKUP_STALE]


def test_unreadable_storage_raises_an_alert(
    backup_settings: SettingsWrapper, alerts: list[tuple[str, str]]
) -> None:
    storage = MemoryStorage()

    def broken_list(prefix: str) -> list[StoredObject]:
        raise OSError("хранилище недоступно")

    storage.list = broken_list  # type: ignore[method-assign]

    with pytest.raises(OSError):
        check_freshness(storage=storage)

    assert [kind for kind, _ in alerts] == [AlertKind.BACKUP_STALE]


# --- Расписание и боевые настройки ----------------------------------------------------------


@pytest.mark.django_db
def test_schedule_command_is_idempotent() -> None:
    call_command("setup_backup_schedule")
    call_command("setup_backup_schedule")

    tasks = {task.task: task for task in PeriodicTask.objects.filter(task__startswith="backups.")}
    assert set(tasks) == {
        "backups.create_backup",
        "backups.verify_backup",
        "backups.check_freshness",
    }
    daily = tasks["backups.create_backup"].crontab
    assert (daily.minute, daily.hour, daily.day_of_week) == ("0", "4", "*")
    assert str(daily.timezone) == "Asia/Almaty"
    weekly = tasks["backups.verify_backup"].crontab
    assert (weekly.hour, weekly.day_of_week) == ("5", "0")
    assert tasks["backups.check_freshness"].interval.every == 6


@pytest.mark.usefixtures("production_storage")
@pytest.mark.parametrize(
    "missing",
    [
        "QFL_BACKUP_S3_ENDPOINT_URL",
        "QFL_BACKUP_S3_ACCESS_KEY",
        "QFL_BACKUP_S3_SECRET_KEY",
        "QFL_BACKUP_S3_BUCKET",
    ],
)
def test_production_does_not_start_without_backup_storage(
    monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    monkeypatch.setattr(base_settings, "QFL_SMS_PROVIDER", "mobizon")
    monkeypatch.setattr(base_settings, "QFL_PUSH_PROVIDER", "fcm")
    monkeypatch.setattr(base_settings, missing, "")

    with pytest.raises(ImproperlyConfigured, match="бэкапов"):
        _reimport_production_settings()


def test_pg_client_major_matches_the_server() -> None:
    """Защита от тихой смены клиента в образе: 17 пишет дамп, который сервер 16 не примет."""
    if shutil.which("pg_dump") is None:
        pytest.skip("pg_dump не установлен")
    version = subprocess.run(["pg_dump", "--version"], capture_output=True, text=True, check=True)
    assert " 16." in version.stdout
