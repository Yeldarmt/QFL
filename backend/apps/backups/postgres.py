"""Разговор с Postgres для бэкапов: снапшот, подсчёт строк, `pg_dump`/`pg_restore`.

Числа строк считаются в том же снапшоте, который получает `pg_dump` (`pg_export_snapshot()`
+ `--snapshot`), поэтому проверка восстановления сравнивает их на точное равенство: любое
расхождение — порча дампа, а не «за ночь кто-то сделал трансфер».

Пароль передаётся через `PGPASSWORD`, а не аргументом: командная строка процесса видна в `ps`
всякому, кто зашёл в контейнер.
"""

import logging
import os
import subprocess
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import psycopg
from psycopg import IsolationLevel, sql

logger = logging.getLogger(__name__)

# Час на одну команду: на базе стенда дамп идёт секунды, но зависший процесс без потолка
# держал бы воркер вечно, и алерт о провале не пришёл бы никогда.
COMMAND_TIMEOUT_SEC = 3600
# Сколько хвоста stderr везти в текст ошибки (и дальше в алерт) — причину видно, чат не тонет.
STDERR_TAIL_CHARS = 500

Runner = Callable[[list[str], dict[str, str]], None]


class BackupError(Exception):
    """Бэкап или проверка восстановления не удались — причина в тексте."""


@dataclass(frozen=True)
class DatabaseParams:
    host: str
    port: str
    name: str
    user: str
    # Не в repr: объект попадает в трейсбеки и локальные переменные событий Sentry.
    password: str = field(repr=False)

    @classmethod
    def from_settings_dict(cls, settings_dict: dict[str, Any]) -> "DatabaseParams":
        return cls(
            host=str(settings_dict["HOST"]),
            port=str(settings_dict["PORT"]),
            name=str(settings_dict["NAME"]),
            user=str(settings_dict["USER"]),
            password=str(settings_dict["PASSWORD"]),
        )

    def with_name(self, name: str) -> "DatabaseParams":
        return replace(self, name=name)

    def cli_args(self) -> list[str]:
        return [f"--host={self.host}", f"--port={self.port}", f"--username={self.user}"]

    def cli_env(self) -> dict[str, str]:
        return {**os.environ, "PGPASSWORD": self.password}

    def connect(self, **kwargs: Any) -> psycopg.Connection[tuple[Any, ...]]:
        return psycopg.connect(
            host=self.host,
            port=self.port,
            dbname=self.name,
            user=self.user,
            password=self.password,
            **kwargs,
        )


def run_command(args: list[str], env: dict[str, str]) -> None:
    """Выполнить `pg_dump`/`pg_restore`; ненулевой код — `BackupError` с хвостом stderr."""
    try:
        subprocess.run(
            args, env=env, check=True, capture_output=True, text=True, timeout=COMMAND_TIMEOUT_SEC
        )
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()[-STDERR_TAIL_CHARS:]
        raise BackupError(f"{args[0]} завершился с кодом {exc.returncode}: {stderr}") from exc
    except subprocess.TimeoutExpired as exc:
        raise BackupError(f"{args[0]} не уложился в {COMMAND_TIMEOUT_SEC} с") from exc


def table_row_counts(cursor: psycopg.Cursor[tuple[Any, ...]]) -> dict[str, int]:
    """Число строк в каждой таблице схемы `public`."""
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'public' ORDER BY 1")
    tables = [row[0] for row in cursor.fetchall()]
    counts: dict[str, int] = {}
    for table in tables:
        cursor.execute(sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier(table)))
        row = cursor.fetchone()
        counts[table] = int(row[0]) if row else 0
    return counts


@dataclass(frozen=True)
class DumpResult:
    row_counts: dict[str, int]
    server_version: int


def dump_database(params: DatabaseParams, path: Path, runner: Runner) -> DumpResult:
    """Снять дамп в формате custom и посчитать строки в том же снапшоте."""
    with params.connect() as conn:
        # REPEATABLE READ, а не умолчание: в READ COMMITTED каждый `count(*)` брал бы свой
        # снапшот, и числа разошлись бы с тем, что увидел `pg_dump`.
        conn.isolation_level = IsolationLevel.REPEATABLE_READ
        with conn.cursor() as cursor:
            cursor.execute("SELECT pg_export_snapshot()")
            row = cursor.fetchone()
            if row is None:
                raise BackupError("Postgres не вернул идентификатор снапшота")
            counts = table_row_counts(cursor)
            # Снапшот жив, пока открыта экспортировавшая его транзакция, — поэтому `pg_dump`
            # зовётся внутри неё, а не после.
            runner(
                [
                    "pg_dump",
                    "--format=custom",
                    f"--snapshot={row[0]}",
                    f"--file={path}",
                    *params.cli_args(),
                    f"--dbname={params.name}",
                ],
                params.cli_env(),
            )
        conn.rollback()
        return DumpResult(row_counts=counts, server_version=conn.info.server_version)


@contextmanager
def scratch_database(admin: DatabaseParams, name: str) -> Iterator[DatabaseParams]:
    """Пустая база `name` на том же сервере на время блока; удаляется в любом исходе."""
    if name == admin.name:
        raise BackupError(f"База проверки восстановления совпадает с рабочей: {name}")
    target = sql.Identifier(name)
    # CREATE/DROP DATABASE не работают внутри транзакции — отсюда autocommit.
    with admin.connect(autocommit=True) as conn:
        # Остаток прошлой проверки, упавшей посреди восстановления (воркер убит по памяти).
        conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(target))
        conn.execute(sql.SQL("CREATE DATABASE {}").format(target))
    try:
        yield admin.with_name(name)
    finally:
        # Сбой уборки не должен подменить исходную причину провала проверки: остаток базы
        # следующая проверка удалит сама (DROP на входе выше).
        try:
            with admin.connect(autocommit=True) as conn:
                conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(target))
        except psycopg.Error:
            logger.exception("Не удалось удалить базу проверки восстановления %s", name)


def restore_database(params: DatabaseParams, path: Path, runner: Runner) -> dict[str, int]:
    """Развернуть дамп в базу `params.name` и вернуть числа строк в ней."""
    runner(
        [
            "pg_restore",
            # Владельцы и гранты — свойства боевого кластера; в базе проверки их ролей может не
            # быть, и восстановление падало бы не из-за дампа, а из-за окружения.
            "--no-owner",
            "--no-privileges",
            "--exit-on-error",
            *params.cli_args(),
            f"--dbname={params.name}",
            str(path),
        ],
        params.cli_env(),
    )
    with params.connect() as conn, conn.cursor() as cursor:
        return table_row_counts(cursor)
