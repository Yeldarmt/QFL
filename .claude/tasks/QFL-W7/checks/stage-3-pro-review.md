# QFL-W7 — этап 3 «Отправитель пушей»: pro-review

База сравнения: `ab5e981` (коммит этапа 2), HEAD = рабочее дерево (untracked-файлы этапа читались напрямую).
Область: `backend/apps/devices/{delivery,push_events,quiet_hours,push/*,models.py,checks.py}`,
`backend/config/{alerts.py,settings/{base,guards,prod}.py}`, `backend/apps/catalog/{models.py,migrations/0004_*,management/commands/setup_team_genitives.py}`,
`backend/apps/ingest/alerts.py`, `backend/apps/providers/management/commands/seed_mock.py`, все `backend/tests/test_devices_*` + `test_catalog_team_genitives.py` + затронутые `test_ingest_alerts.py`/`test_accounts_sms_provider.py`.

Независимо перепрогнано (не только со слов автора): `ruff check . && ruff format --check .` — чисто;
`mypy .` — 0 ошибок (194 файла); `pytest` — весь пакет зелёный (exit 0), плюс отдельно все тесты
этапа; `makemigrations --check --dry-run` — «No changes detected».

## Сводка
🔴 critical: 0
🟠 major: 0
🟡 minor: 0
⚪ nit: 1

## Находки
⚪ `backend/apps/devices/models.py:51` (PushDelivery) / нет `admin.py` в `apps/devices/` вовсе (ни этот этап, ни предыдущие) — журнал отправок недоступен для ручного разбора инцидента через админку, только через shell/БД. Фикс: если это не осознанный выбор проекта (в devices/ admin.py в принципе не заводили и для Device), заводить не обязательно сейчас — не блокер этапа, отметить на будущее при инцидент-раннбуке недели 8.

## Адверсариально перепроверено и подтверждено корректным (не находки, фиксирую, чтобы не искать заново)
- Гонка резервации `PushDelivery` (`delivery.py:_reserve`): вставка обёрнута в `transaction.atomic()`, конфликт ловится по `IntegrityError` от частичного `UniqueConstraint(device, dedup_key; status in pending/sent)` — конкурентная вставка двух воркеров не даёт дубль, тест `test_a_fresh_reservation_still_blocks_a_second_send` это покрывает через уже существующую запись. Освобождение брошенных резерваций (`STALE_RESERVATION=5 мин`) не может задеть живую отправку, потому что HTTP-таймаут FCM — 10 сек (`push/fcm.py:REQUEST_TIMEOUT_SEC`), запас на три порядка.
- Секреты: push-токен не логируется боевым каналом (`push/fcm.py` — только `type(error).__name__`, без `str(exc)`/URL); access-токен и тело ответа token-эндпоинта — то же; `config/alerts.py` не логирует URL с токеном бота Telegram. Всё это дополнительно проверено тестами (`test_devices_fcm.py::test_refused_access_does_not_leak_the_response_body`, `::test_network_failure_does_not_leak_the_push_token`), тесты реально гоняют сборку сообщения через `respx` и `caplog`, не моки поверх утверждений.
- Перенос `TELEGRAM_ALERT_*` в `config/alerts.py`: поведение (текст сообщения, `disable_notification`, обработка `HTTPStatusError`/`HTTPError`, лог всегда) перенесено дословно; `apps/ingest/alerts.py` стал тонкой обёрткой (`AlertKind` + `send_alert` → `send_telegram_alert(SOURCE, ...)`), второй копии правила «не логировать URL с токеном» не осталось. `test_ingest_alerts.py` актуализирован под новый источник `TELEGRAM_API`.
- Дубли с этапами 1–2: новые имена этапа 3 (`Audience`, `PushRequest`, `DeliveryReport`, `deliver`, `PushEvent`, `Text`, `RenderedPush`, `event`, `render`, `is_quiet`, `describe`, `PushMessage`, `PushSender`, `PushError`/`PushUnavailableError`/`PushRejectedError`/`PushTokenInvalidError`, `ConsolePushSender`, `FcmPushSender`, `ServiceAccount`, `load_service_account`, `get_push_sender`, `available_push_sender_codes`, `send_telegram_alert`, `check_push_config`, `refuse_dev_only_push_provider`, `setup_team_genitives`) не пересекаются со списком экспортов этапов 1–2 (`DeviceDetachView`, `DeviceRegisterView`, `DeviceRegistrationSerializer`, `DeviceSerializer`, `DeviceTokenSerializer`, `PushCategory`, `Registration`, `check_monitoring_config`, `deactivate_device`, `detach_device`, `drop_secret_logs`, `init_sentry`, `is_addressed`, `is_secret_key`, `is_urgent`, `known_categories`, `register_device`, `resolve_push_settings`, `scrub_event`). Отправитель зовёт существующий `services.deactivate_device` (первый вызов шва, оставленного этапом 2) — не дублирует его.
- `checks.py`/`guards.py` — двойная защита (Django system check `Error` + жёсткий `refuse_dev_only_push_provider` в `prod.py`) не новодел: буквально повторяет уже принятый в репо паттерн `apps/accounts/checks.py` + `refuse_dev_only_sms_provider`, списки `DEV_ONLY_*_PROVIDERS` разведены по своим модулям и не разошлись.
- Тихие часы (`quiet_hours.py`): полночь через переход суток, включительность левой границы/открытость правой, недозаполненное окно (одна граница), нулевое окно, неизвестная таймзона клиента — всё покрыто тестами и логика соответствует критериям приёмки; проверка идёт по `Device.timezone`, а не по серверной зоне.
- `push_events.py`: реестр параметров закреплён тестом `test_declared_params_match_the_templates` (используемые плейсхолдеры == объявленные params, в обе стороны) — забытый или лишний параметр не пройдёт тесты. Казахский родительный падеж и фолбэк `without_case` проверены на реальных строках; остальные языки — что не требуют второго поля.
- `Team.name_kk_genitive` / `setup_team_genitives`: идемпотентность, полнота списка (сверка с фикстурой 16 клубов через сравнение множеств названий, а не количества), громкий отчёт о неизвестном клубе в `stderr` — всё есть в тестах и реально исполняется (`call_command`).
- Аудитория рассылки (`_devices`): адресные категории (`deadline_24h/1h`, `my_players_points`) исключают `user IS NULL`, справочные — нет; пустая аудитория — явная ошибка вызова (`ValueError`), а не тихое «всем». Соответствует решению kickoff 7 и покрыто тестами `TestAddressing`.
- OpenAPI/контракт не тронут: `PushDelivery` не появляется ни в сериализаторах, ни во вьюхах, ни в `urls.py` — подтверждено `grep`; `makemigrations --check` подтверждает отсутствие несинхронизированных изменений моделей.

## Вердикт
**Approve**

## Что проверено
Прочитаны целиком все новые/изменённые файлы этапа (transport `push/{base,console,fcm,factory}`, `delivery.py`, `push_events.py`, `quiet_hours.py`, модель `PushDelivery` + миграция, `config/alerts.py` + рефактор `ingest/alerts.py`, `checks.py`/`guards.py`/`settings/{base,prod}.py`, `Team.name_kk_genitive` + `setup_team_genitives` + `seed_mock`, все 6 тестовых файлов этапа). Независимо перепрогнаны `ruff`, `mypy`, полный `pytest` (зелёный) и тесты этапа отдельно, `makemigrations --check`. Адверсариально перепроверены: гонка резервации журнала, отсутствие секретов в логах (по коду и по тестам), корректность переноса алертов без потери поведения и без второй копии, отсутствие дублей с реестром экспортов этапов 1–2, тихие часы на границах и с некорректной/непустой таймзоной, полнота реестра текстов пуша по языкам и параметрам, нетронутость контракта `/devices/`.
