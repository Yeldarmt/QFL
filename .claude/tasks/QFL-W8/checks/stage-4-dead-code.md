# QFL-W8 · этап 4 · dead-code

База: рабочее дерево vs `9de57c6` (этап 3), включая untracked. Диф:
`.claude/tasks/QFL-W8/STAGES.md`, `backend/apps/catalog/models.py`,
`backend/apps/ingest/aggregation.py`, `backend/apps/matches/models.py`,
`backend/apps/providers/capabilities.py`, `backend/scripts/audit_minutes.py`,
`backend/apps/catalog/admin.py` (new), `backend/apps/catalog/migrations/0005_playeravailability.py` (new),
`backend/apps/fantasy/availability.py` (new), `backend/apps/fantasy/ownership.py` (new),
`backend/tests/test_fantasy_availability.py` (new), `backend/tests/test_fantasy_ownership.py` (new).

## Находки: удалить — 0 / под вопросом — 0

Осиротевших символов, файлов, ассетов или ключей локалей от этого дифа не найдено.

## Проверка консолидации DISMISSAL_TYPES (главный кандидат на сироты)

| # | Что | Где | Почему могло осиротеть | Как проверено | Уверенность |
|---|-----|-----|------------------------|----------------|-------------|
| — | локальный кортеж `DISMISSAL_TYPES` в `ingest/aggregation.py` | `backend/apps/ingest/aggregation.py:26` (было) | заменён на `MatchEvent.DISMISSAL_TYPES`, старое определение удалено дифом | `grep -rn "DISMISSAL_TYPES" backend` — 5 совпадений: 1 определение (`matches/models.py:162`) + 4 использования через `MatchEvent.DISMISSAL_TYPES` (`aggregation.py` ×2, `audit_minutes.py` ×1, `fantasy/availability.py` ×1); ни одного прямого импорта старого локального имени нигде не осталось | высокая — сироты нет, сама находка не подтвердилась |
| — | локальный кортеж `DISMISSAL_TYPES` в `scripts/audit_minutes.py` | `backend/scripts/audit_minutes.py:39` (было) | то же | то же grep | высокая |
| — | импорт `MatchEvent` в обоих файлах после удаления локальной константы | `aggregation.py:19`, `audit_minutes.py:33` | если бы `MatchEvent` использовался только для старого `DISMISSAL_TYPES`, импорт осиротел бы | прочитал оба файла целиком: `MatchEvent` используется дальше по файлу (`MatchEvent.EventType.*`, `on_pitch_intervals`, ORM-фильтры) — импорт живой | высокая |

Импортов, ставших неиспользуемыми из-за удаления копий константы, нет.

## Осознанно оставлено (ждёт потребителя по плану STAGES.md)

Публичные символы новых модулей `apps/fantasy/availability.py` и `apps/fantasy/ownership.py`
сейчас вызываются только из тестов (`tests/test_fantasy_availability.py`,
`tests/test_fantasy_ownership.py`), не из вьюх/сериализаторов. Это не находка чекера, а
зафиксированное решение kickoff этапа 4 (`STAGES.md`, критерий «отметка видна в прайс-листе»
помечен `[витрина — критерий этапа 5]`): витрина прайс-листа — этап 5, карточка игрока — этап 6.

- `apps/fantasy/availability.py`: `Origin`, `Availability`, `injuries_supported()`,
  `availability_for_round()`, `suspended_player_ids()` — потребитель: прайс-лист (этап 5) и
  карточка игрока (этап 6).
- `apps/fantasy/ownership.py`: `SeriesOwnership`, `SeriesOwnership.share()`, `ownership()` —
  потребитель: прайс-лист (этап 5, «% выбора»).
- `apps/catalog/admin.py` (`PlayerAvailabilityAdmin`) — потребитель: администратор через
  Django admin, вызывающего кода в приложении не требует по конструкции; подключается
  автодискавери Django (`admin.py` в составе `INSTALLED_APPS`-приложения `catalog`), явного
  импорта нигде не требуется — проверено (`apps/catalog/apps.py` — обычный `AppConfig`, без
  кастомного `ready()`, конфликтов имён в реестре admin нет).
- `PlayerAvailability.source_status/source_note/source_synced_at` — поля-шов под будущий
  источник травм (решение kickoff «Приём травм из внешнего источника в этап не входит»),
  сейчас заполняются только вручную в тестах; читаются в `availability.py` (`source_trusted`,
  `mark.source_status`) — не пустой контракт, а часть уже написанной логики старшинства статусов.

## Что смотрел (грепы)

- `DISMISSAL_TYPES` по всему `backend/` — 0 висячих ссылок на удалённые копии.
- `injuries_supported`, `availability_for_round`, `suspended_player_ids`, `ownership(`,
  `SeriesOwnership`, `.share(`, `Origin.`, `Availability(`, `PlayerAvailability`,
  `PlayerAvailabilityAdmin`, `has_injuries` — по всему `backend/` (код + тесты + миграции).
- Сверил миграцию `0005_playeravailability.py` с полями модели `PlayerAvailability` — 1:1,
  расхождений нет.
- Прочитал `apps/fantasy/availability.py`, `apps/fantasy/ownership.py`, `apps/catalog/admin.py`
  целиком — недостижимых веток/хвостов после ранних `return` не нашёл.
- Импорты в изменённых `aggregation.py` и `audit_minutes.py` — все использованы после правки.

Область только backend (mobile/landing в этом дифе не затронуты).
