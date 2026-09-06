# Dead code — QFL-W7, этап 3 «Отправитель пушей»

База сравнения: `ab5e981` (коммит этапа 2), HEAD = рабочее дерево (untracked-файлы включены вручную).

## Итог

**0 удалить / 1 под вопросом.** Перенос телеграм-канала алертов в `config/alerts.py` выполнен
без сирот; `deactivate_device` подключён к продакшн-коду.

## Находки на удаление

Нет. Ничего не осиротело из-за этого этапа.

## Под вопросом

| # | Что | Где | Почему может быть мёртвым | Что не подтверждено |
|---|-----|-----|---------------------------|----------------------|
| 1 | `quiet_hours.describe()` | `backend/apps/devices/quiet_hours.py:61` | Функция объявлена («окно тихих часов строкой для логов и отчётов»), но ни один продакшн-модуль её не зовёт — только `backend/tests/test_devices_quiet_hours.py:99-100`. Это не «осиротело» в строгом смысле (файл целиком новый, диф ничего не заменял), но явно ненулевой риск: функция написана под будущего потребителя, которого в этом этапе ещё нет. | Не файл этапа 3 сам его использует; вероятный потребитель — админка/логи задач этапов 4-5 (`delivery.py._report`, где сейчас логируется только счётчик `report.quiet_hours`, без окна). Нужен ответ автора: это заготовка под следующий этап или забытый вызов в `_report`/сериализаторе устройства. |

## Осознанно оставлено

- **`Team.name_kk_genitive` (`backend/apps/catalog/models.py:66`) и `params=("team_genitive", ...)` в `FAVORITE_TEAM_GOAL` (`backend/apps/devices/push_events.py:164`).** Поле заполняется командой `setup_team_genitives`, читается только тестами (`test_catalog_team_genitives.py`) и упомянуто в docstring `push_events.py`, но ни один продакшн-вызов `deliver()` с `dedup_key`/`params`, несущими `team_genitive`, в этом этапе не появляется — по докстрингу `delivery.py:1-20` эта задача явно за этапами 4-5 («задачи этапов 4 и 5»). Не дефект этапа 3: инфраструктура подготовлена намеренно, потребитель придёт позже.
- **`AlertKind`, `SOURCE`, `send_alert` в `backend/apps/ingest/alerts.py`.** После переноса тела в `config/alerts.py` модуль стал тонкой обёрткой, но остаётся публичным API ingest: `apps/ingest/tasks.py:28`, `apps/ingest/mappers.py:16`, `tests/test_ingest_mappers.py:14`, `tests/test_ingest_tasks.py:18` продолжают импортировать именно из `apps.ingest.alerts`, не из `config.alerts`. Задвоения путей импорта нет — `config.alerts.send_telegram_alert` вызывается только из `apps/ingest/alerts.py` и `apps/devices/delivery.py`.
- **`PushRejectedError`, `PushUnavailableError`, `ServiceAccount`, `load_service_account`, `ConsolePushSender`** — выглядят используемыми только тестами при грепе по этим именам, но все реально возбуждаются/вызываются в продакшн-коде `backend/apps/devices/push/fcm.py` (строки 129-208) и `backend/apps/devices/push/factory.py` (`ConsolePushSender` — в `PUSH_SENDERS`). Тестовые импорты — дополнительные потребители, не единственные.

## Что проверено (методология)

1. **Перенос алертов ingest → config.**
   - `git diff ab5e981 -- backend/apps/ingest/alerts.py` — тело `send_alert` вычищено, константы `TELEGRAM_API`/`SEND_TIMEOUT_SEC` и импорты `logging`/`httpx`/`django.conf.settings` из модуля убраны целиком (не осталось неиспользуемых импортов — файл прочитан полностью).
   - `grep -rn "TELEGRAM_API" backend --include="*.py"` — единственное определение в `config/alerts.py`, единственный внешний потребитель — `tests/test_ingest_alerts.py` (импортирует уже из `config.alerts`, диф это подтверждает).
   - `grep -rn "SEND_TIMEOUT_SEC" backend --include="*.py"` — только в `config/alerts.py`, дублей не осталось.
   - `grep -rn "ingest.alerts\|apps\.ingest\.alerts" backend --include="*.py"` — 5 живых импортов `AlertKind`/`send_alert` из ingest (tasks.py, mappers.py, 2 тестовых файла) — старый путь остаётся правильным для этих символов, задвоения с `config.alerts` нет (там их не существует).
   - `grep -rn "send_telegram_alert" backend --include="*.py"` — 2 продакшн-вызова (`apps/ingest/alerts.py`, `apps/devices/delivery.py`) плюс тест `test_devices_delivery.py` (monkeypatch) — один канал, не два.
2. **`deactivate_device`.**
   - `grep -rn "deactivate_device" backend --include="*.py"` → продакшн-вызов подтверждён в `backend/apps/devices/delivery.py:245` (`_send`, ветка `PushTokenInvalidError`), плюс тесты `test_devices_services.py`. Осиротевший статус этапа 2 закрыт.
3. **`known_categories`.**
   - `grep -rn "known_categories" backend --include="*.py"` → используется в `backend/apps/devices/serializers.py:28,73,77` (валидация категорий). Живой.
4. **`quiet_hours.describe`.**
   - `grep -rn "describe" backend/apps/devices` и полное чтение `quiet_hours.py` и `delivery.py` → вызовов вне тестов не найдено. Оставлен как «под вопросом» (см. выше), не как «удалить» — файл целиком новый, значит по строгому определению дифа сиротой не является, но потребителя в продакшне не нашёл ни один грep.
5. **`is_urgent`/`is_addressed`/`URGENT_CATEGORIES`/`ADDRESSED_CATEGORIES`** (новые в `push_categories.py`) — оба предиката используются в `delivery.py:143,174,236`. Живые.
6. **Модуль `apps/devices/push/*` (factory/base/console/fcm)** — все классы исключений, `ServiceAccount`, `load_service_account`, коды `PUSH_SENDERS` имеют продакшн-потребителей внутри самого пакета (`fcm.py` возбуждает исключения `base.py`, `factory.py` держит реестр обоих отправителей) — грепом подтверждено, дублирующих реестров не найдено.
7. **`DEV_ONLY_PUSH_PROVIDERS`, `refuse_dev_only_push_provider`, `check_push_config`, коды `devices.W002/E001/E002`** — подключены: `apps.py` регистрирует `check_push_config`, `prod.py` вызывает `refuse_dev_only_push_provider(QFL_PUSH_PROVIDER)`, тест `test_devices_push_sender.py` покрывает оба пути.
8. **`name_kk_genitive`/`GENITIVES`/`setup_team_genitives`** — поле читается только тестами и упомянуто в докстринге `push_events.py`; продакшн-consumer (передача `team_genitive` в `deliver()`) отсутствует, но по докстрингу `delivery.py` это явно зона этапов 4-5, не этого дифа — отнесено в «осознанно оставлено», не в «под вопросом», так как отсутствие потребителя здесь спроектировано, а не побочный эффект переноса/замены.
9. **Общий скан импортов** — `grep -rn "import alerts"`, `grep -rn "from config import alerts"`, `grep -rn "config\.alerts"` по всему `backend` — единственный модуль-источник `config/alerts.py`, второго пути импорта той же функциональности не появилось.

Область просмотра: полный `git diff ab5e981` (15 изменённых файлов) + все untracked-файлы этапа
(`delivery.py`, `push_events.py`, `quiet_hours.py`, `push/*`, `config/alerts.py`,
`setup_team_genitives.py`, 2 миграции, 6 тестовых файлов), прочитанные целиком или построчно
сверенные grep'ом.
