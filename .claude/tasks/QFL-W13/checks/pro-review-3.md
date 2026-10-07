# pro-review — QFL-W13, этап 3 (бэкапы Postgres)

Режим: stage, база HEAD (926f16a), диф = рабочее дерево + backend/apps/backups/, backend/tests/test_backups.py.
Ruff/mypy/pytest в окружении ревьюера недоступны (не установлены) — статический разбор.

Вердикт: **Approve with comments** (critical 0, major 1, minor 4, nit 2; отброшено при перепроверке 5).

## Находки

MAJOR
1. backend/config/settings/guards.py:76 — `refuse_missing_backup_storage` — почти дословная копия `refuse_missing_media_storage` (то же условие на 4 строки, отличается только текст), и ещё одна копия проверки в `apps/backups/storage.py:60-62`. Фикс: общий приватный `_refuse_missing_s3(label, names_and_values)` в guards.py, обе публичные функции — тонкие обёртки; `from_settings` может звать ту же функцию.

MINOR
2. backend/apps/backups/postgres.py:36 — `DatabaseParams` — dataclass с `password: str`; repr (трейсбек, Sentry с локальными переменными) выводит пароль. Фикс: `password: str = field(repr=False)`.
3. backend/apps/backups/storage.py:86 — `delete_objects` возвращает HTTP 200 с `Errors` в теле, ответ не проверяется: сбой удаления ротацией пройдёт молча, бакет будет расти. Фикс: `if resp.get("Errors"): raise BackupError(...)`.
4. backend/apps/backups/postgres.py:147 — `DROP DATABASE` в `finally`: если он упадёт, он подменит исходное исключение (AC-3: причина FAIL потеряется в алерте). Фикс: обернуть drop в try/except с `logger.exception`, исходное исключение не терять. Аналогично `send_alert` в except (services.py:173, 248) не должен маскировать исходную ошибку (сейчас `send_telegram_alert` ловит только httpx.HTTPError).
5. backend/tests/test_backups.py:171 — нет теста, который доказывает заявленное свойство снапшота: строка, вставленная между `pg_export_snapshot()` и `pg_dump`, не должна попасть ни в дамп, ни в манифест. Без него тест пройдёт и при потере `--snapshot`/REPEATABLE READ. Фикс: runner-обёртка, которая перед вызовом `pg_dump` вставляет Team через отдельное соединение, затем `verify_latest_backup` — счёт совпадает.

NIT
6. backend/apps/backups/services.py:171 — сбой ротации после успешной выгрузки уходит алертом «бэкап не удался», хотя бэкап снят. Громко — это верно, но формулировка вводит в заблуждение; можно отдельным kind либо пояснением в message.
7. backend/apps/backups/postgres.py:73 — `COMMAND_TIMEOUT_SEC = 3600` равен умолчанию Redis `visibility_timeout` (1 ч) при `CELERY_TASK_ACKS_LATE`: задача дольше часа была бы выдана второму воркеру. На объёмах стенда недостижимо; поднять `visibility_timeout` при росте базы.

## Проверено и отброшено
- «`pg_export_snapshot` не первым в транзакции» — первый запрос после установки isolation_level открывает REPEATABLE READ, корректно (postgres.py:109-111).
- «`pg_dump` после выхода из транзакции» — внутри `with`, rollback только после (postgres.py:118-129).
- SQL-инъекции в именах таблиц/БД — везде `sql.Identifier` (postgres.py:92,138-148); имя БД из env, не пользовательский ввод.
- Пароль в argv — только `PGPASSWORD` в env (postgres.py:57-60), в тексте ошибки лишь `args[0]` и хвост stderr.
- Утечка недели при смене ISO-года / UTC-vs-Almaty — `isocalendar()` по `localtime`, тест `test_weeks_are_counted_in_almaty_time_not_utc`.
- Повторная доставка (acks_late/reject_on_worker_lost) при OOM: create — новый stamp, оборванная пара подчищается (`services.py:206`); verify — остаток временной БД снимается `DROP ... IF EXISTS WITH (FORCE)` на входе (postgres.py:142).

## Дубли с инвентарём
Новый S3-клиент (`storage.py`) не дубль `STORAGES` из prod.py — другая цель (boto3 напрямую, свои креды), обоснование в докстринге. `apps/backups/alerts.py` повторяет паттерн `ingest/alerts.py` (AlertKind + send_alert) — это ожидаемый паттерн, канал общий (`config/alerts.py`). Дубль только в п.1.

## AC
- AC-1 — PASS (pytest): дамп > 0 байт проверяется до выгрузки (services.py:155-157), пара `daily/qfl-<ts>.dump`+`.json` в бакете (services.py:169-170, ключи services.py:78-79); тест test_backups.py:171-189. Live — на стороне пользователя.
- AC-2 — PASS: `except Exception` → `send_alert(BACKUP_FAILED)` → `raise` (services.py:172-178), `source=backup` (alerts.py:10); задача не глотает (tasks.py:15); тесты test_backups.py:192-235.
- AC-3 — PASS (pytest): восстановление в `qfl_restore_check` (services.py:239-240), сверка с манифестом (services.py:241-246), OK/FAIL в лог (services.py:253,256), алерт RESTORE_FAILED (services.py:248); временная БД удаляется в `finally` (postgres.py:144-148); тесты test_backups.py:266-316 проверяют отсутствие БД.
- AC-4 — PASS: `moment - latest.stamp > 26 ч` → BACKUP_STALE (services.py:297-304), порог base.py:`QFL_BACKUP_STALE_HOURS`; тесты test_backups.py:352-381.
- AC-5 — PASS: `select_expired` services.py:111-133, последний неудаляем (`max(daily,1)`, services.py:121), пара дамп+манифест удаляется вместе (services.py:208-214); недельные по ISO-неделе Алматы (services.py:136-138); тесты test_backups.py:117-168, 237-253.
- AC-6 — не проверено (live: user-side) — рецепт в deploy/README.md раздел «Полное восстановление на отдельном инстансе» статически согласован с `pg_restore --no-owner --no-privileges` (postgres.py:158-159).
