# Dead code — QFL-W7, этап 4 «Пуши дедлайна и очков»

База сравнения: `git diff b7c350f` + неотслеживаемые `backend/apps/fantasy/notifications.py`,
`backend/tests/test_fantasy_notifications.py`.

## Итог

0 удалить / 0 под вопросом. Ничего не осиротело.

## Что проверено (по пунктам из промпта)

**1. Старые коды `deadline_24h` / `deadline_1h` (события) → замена на 6 новых (`_set`/`_carried`/`_empty`).**
- `git grep -n '"deadline_24h"\|'"'"'deadline_24h'"'"'\|"deadline_1h"\|'"'"'deadline_1h'"'"''` по всему репо (py/dart/md/yaml/yml/json) — единственные совпадения это `backend/apps/devices/push_categories.py:23-24` (`PushCategory.DEADLINE_24H = "deadline_24h"`, `DEADLINE_1H = "deadline_1h"`) и миграция `0002_pushdelivery.py` с теми же значениями choices. Это отдельная сущность — **категория** пуша (осталась без изменений, три события `_set/_carried/_empty` на горизонт по-прежнему принадлежат одной категории DEADLINE_24H/DEADLINE_1H), а не код события `PushEvent.code`. Не путать: этап не трогал `push_categories.py`, дифа там нет.
- Отдельно грепнул Python-идентификаторы `DEADLINE_24H`/`DEADLINE_1H` без суффикса `_SET/_CARRIED/_EMPTY` — все совпадения это `PushCategory.DEADLINE_24H`/`DEADLINE_1H` (категория, живая) в `push_events.py` (поле `category=`) и в тестах (`push_settings={PushCategory.DEADLINE_1H: False}` и т.п.) — тоже категория, не код события.
- `mobile/` и `docs/` — 0 совпадений (`grep -rn "deadline_24h\|deadline_1h"`); mobile ещё не начат по плану (W3), фикстур с этими кодами не нашлось нигде (`find … -name '*.json' | xargs grep -l` — единственное совпадение `.mypy_cache`, не часть репозитория/артефакт линтера, не источник правды).
- Все места, где раньше стоял литерал `event="deadline_1h"`/`"deadline_24h"` (тесты `test_devices_delivery.py`, `test_devices_push_events.py`, `test_devices_fcm.py`, `test_devices_push_sender.py`, `PushDelivery.objects.create(event=...)`), в дифе заменены на `deadline_1h_set`/`deadline_24h_set` — актуальные копии, старых не осталось.
- Прозаические упоминания `deadline_1h`/`deadline_24h` в докстринге `delivery.py` (описание «Исключение одно — `deadline_1h`… `deadline_24h` отбрасывается тоже, но возвращается сам») — это комментарий-документация про категорию/поведение (is_urgent по категории), не ссылка на удалённый код-символ; код по-прежнему живой.
- **Вывод:** переименование кодов событий полное, хвостов не осталось.

**2. `RecordingSender` — переезд из `test_devices_delivery.py` в `conftest.py`.**
- `grep -rn "RecordingSender" backend --include='*.py'` — единственное определение класса: `backend/tests/conftest.py:61`. В `test_devices_delivery.py` определения нет (диф подтверждает удаление блока класса), есть только `from tests.conftest import RecordingSender` (строка 27) и использования. `test_fantasy_notifications.py` импортирует того же `RecordingSender` из `tests.conftest` (строка 32) — вторая копия не создана.
- Импорты `PushSender`, `PushMessage` из `apps.devices.push.base`, оставшиеся в `test_devices_delivery.py` после переезда класса, не осиротели: `PushSender` используется в определении локального класса `HalfBroken(PushSender)` (строка 410), `PushMessage` — в его методе `send(self, message: PushMessage)` (строка 413).
- `ruff check` (в контейнере `web`, baseline 0) на `tests/conftest.py` и `tests/test_devices_delivery.py` — чисто, F401 (unused import) не сработал.
- **Вывод:** переезд чистый, второй копии и осиротевших импортов нет.

**3. Символы «на будущее» в `backend/apps/fantasy/notifications.py`.**
- Прочитан файл целиком (307 строк). Публичные функции: `send_deadline_reminders` → вызывается из `apps/fantasy/tasks.py::send_deadline_reminders_task` (новая celery-задача, зарегистрирована в `setup_fantasy_schedule.py` на 1 час — диф подтверждён). `notify_round_points` → вызывается из `tasks.py::recalculate_round_points`. `notify_recalculated_rounds` → вызывается из `tasks.py::recalculate_active_rounds_task`. Все три — с реальным продакшн-потребителем, не «на будущее».
- Приватные хелперы `_remind`, `_squad_states`, `_summary`, `_corrections`, `_teams_with_squad`, `_points_groups`, `_params` — все вызываются внутри файла по цепочке от трёх публичных функций (трассировка по коду, не только грепом).
- Датаклассы/enum `SquadState`, `Horizon`, `HORIZONS`, `Reminder`, `PointsNotice` — используются на месте (типы полей, ключи словаря событий, возвращаемые значения). `Reminder.duplicates` и `PointsNotice.summary_sent/corrections_sent` читаются в `tasks.py` (лог и возврат `pushed`/`sent`).
- `ruff check` на `notifications.py` — чисто (не подсветил неиспользуемых символов).
- Аналог прошлой находки (`quiet_hours.describe()` этапа 3, функция без потребителя) на этом этапе **не воспроизвёлся** — не найдено.
- **Вывод:** символов без потребителя не появилось.

**4. Осиротевшие константы/поля в `apps/devices/delivery.py` после появления параметра `sender`.**
- Диф `delivery.py`: сигнатура `deliver()` получила `sender: PushSender | None = None`; внутри локальная переменная переименована `sender` → `channel` (чтобы не конфликтовать с параметром), значение `channel = sender or get_push_sender()`; вызов `_send(sender, ...)` → `_send(channel, ...)`. Прочитан весь файл (`delivery.py`, включая `_send`, `DeliveryReport`, `Audience`, `PushRequest`) — переименование локальной переменной не оставило поля/константы без потребителя: `get_push_sender` по-прежнему используется (как фолбэк), импорт не осиротел.
- Других полей/констант, добавленных или задетых этим изменением, в файле нет — диф ограничен сигнатурой одной функции и переименованием одной локальной переменной.
- **Вывод:** ничего не осиротело.

## Осознанно оставлено

- `PushCategory.DEADLINE_24H` / `DEADLINE_1H` (`backend/apps/devices/push_categories.py`) и их значения `"deadline_24h"`/`"deadline_1h"` в миграции `0002_pushdelivery.py` — это категория пуша (используется в `is_urgent`, тумблерах `Device.push_settings`, `URGENT_CATEGORIES`), а не переименованный код события `PushEvent.code`. Строкового совпадения с удалёнными кодами событий недостаточно для вывода «мёртвый» — разные пространства имён по конструкции модуля (`push_categories.py` vs `push_events.py`).
- Прозаические упоминания `deadline_1h`/`deadline_24h` в докстрингах (`delivery.py`, `push_events.py`, `notifications.py`) как краткого обозначения категории/горизонта — не код-ссылки, удалять нечего.

## Под вопросом

Пусто — все четыре пункта промпта подтверждены (удалить/оставить) с достаточной уверенностью, дополнительных непроверенных хвостов не обнаружено.
