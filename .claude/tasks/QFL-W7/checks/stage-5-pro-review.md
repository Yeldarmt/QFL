# QFL-W7 · Этап 5 · pro-review

База: `git diff 190bb9d` (некоммиченные правки) + `backend/apps/matches/notifications.py`,
`backend/apps/devices/migrations/0003_device_favorite_team_and_more.py`,
`backend/tests/test_matches_notifications.py`.

Прочитаны целиком: `apps/devices/delivery.py`, `apps/devices/models.py`, `apps/devices/serializers.py`,
`apps/fantasy/notifications.py` (диф), `apps/ingest/mappers.py` (диф + окружение), `apps/ingest/tasks.py`,
`apps/matches/notifications.py`, `apps/devices/push_categories.py`, `apps/devices/push_events.py` (контекст),
`apps/fantasy/models.py` (контекст FantasySquad/FantasyRoundMatch), миграция 0003, все изменённые тесты,
`docs/openapi.yaml` + Dart-модели. Прогнаны `ruff check .` (0), `mypy .` (0, 198 файлов), `pytest` (818 passed,
100%), `makemigrations --check --dry-run` (no changes). Решения kickoff этапа 5 в STAGES.md прочитаны и
сверены с кодом — реализация им соответствует.

## Находки

🔴 Critical: 0
🟠 Major: 1
🟡 Minor: 1
⚪ Nit: 0

---

🟠 **Major** `backend/apps/ingest/tasks.py:165-201` (`sync_matches`) — при ошибке ЛЮБОГО матча в проходе
безвозвратно теряются УЖЕ накопленные пуши «матч начался»/«матч закончился» по остальным матчам того же
прохода.

Проблема: `changes` копится в обоих циклах (`upsert_match_with_changes` по календарю,
`_ingest_match_details` по матчам у кикоффа), но `notifications.notify_match_changes_many(changes)`
вызывается только в самом конце функции. `except (ProviderError, IngestError, DatabaseError): _alert_for(...);
raise` (строки 185-187) отдаёт алерт и пробрасывает исключение раньше, минуя вызов рассылки — весь список
`changes` выбрасывается вместе со стеком.

Конкретный сценарий: в окне календаря 8 матчей; матч №1 только что перешёл SCHEDULED→LIVE (переход попадает
в отчёт ИМЕННО здесь — `_matches_near_kickoff()` видит статус ДО обновления, а `sync_live_matches` матч уже
не застанет, потому что берёт выборку по уже-LIVE статусу, см. `_live_matches()`/`services.live_matches()`);
матч №2 в том же проходе валит `IngestError` (например, «неизвестный статус матча» или конфликт-строка
`upsert_match_with_changes` — источник по `docs/data-audit.md`/`ingest-verification.md` известно грязный).
Исключение пробрасывается, DB-запись матча №1 УЖЕ сохранена (upsert случился раньше исключения), но
`notify_match_changes_many` не позвала `deliver`. На следующем успешном проходе `status_before` матча №1
читается из уже обновлённой БД (LIVE), совпадает с текущим статусом — `kicked_off` вернёт `False` навсегда,
пуш «Матч начался» для этого матча не уйдёт никогда, без единого следа кроме общего ingest-алерта. Голы
внутри того же провала теоретически восстановимы через `sync_live_matches` (использует независимый,
per-match try/except и `was_delivered`-дедуп по счёту), но переход в LIVE — нет: это единственное место,
которое его видит.

Ни один из добавленных тестов (`test_ingest_tasks.py`, `test_matches_notifications.py`) не покрывает этот
путь — единственный интеграционный тест (`test_live_sync_hands_the_goal_to_the_push_sender`) проверяет
только happy path `sync_live_matches`.

Фикс: рассылать то, что уже собрано, до пробрасывания исключения — например:
```python
except (ProviderError, IngestError, DatabaseError) as exc:
    notifications.notify_match_changes_many(changes)
    _alert_for(exc, {"task": "sync_matches"})
    raise
```
(и аналогично для ветки `if not window: raise IngestError(...)`, где `changes` от `_matches_near_kickoff()`
тоже может быть непустым). Стоит добавить тест: провайдер валит `IngestError` на втором из двух матчей —
первый успел перейти в LIVE — после `raise` устройство всё равно получает `match_started`.

---

🟡 **Minor** `backend/apps/matches/notifications.py:266-293` (`_announce_status`, `_announce_lineups`) —
`_watchers(match)` (а с ним `fantasy.notifications.owners_watching`, отдельный DB-запрос с join через
`FantasySquad`) пересчитывается заново на каждый повод одного матча в одном проходе. Матч, у которого в один
проход одновременно случились «начался» и «закончился» (решение kickoff 5 этапа 5 прямо это допускает,
см. докстрок `_status_notices`), даёт 2 одинаковых запроса; если в тот же проход ещё и составы объявились —
3. Не баг (аудитория не расходится между вызовами), но лишние round-trip'ы на путь, который ходит каждые
30 секунд.

Фикс: посчитать `_watchers(match)` один раз в `_announce` и передать audience параметром в
`_announce_status`/`_announce_lineups` вместо пересчёта внутри каждой.

## Проверено отдельно и подтверждений не нашло (адверсарпроверка, отброшено)

- Дедуп гола по счёту (решение kickoff 2) и его цена (лишняя строка события при правке минуты) — покрыты
  тестом `test_stale_duplicate_event_inflates_the_score_it_announces` нарочно, это документированный,
  принятый долг ingest, не рассылки — не finding.
- Гость vs вошедший пользователь (`Device.favorite_team` читается только при `user IS NULL`) —
  `_devices()` в `delivery.py` корректно разделяет `user__favorite_team_id` и
  `user__isnull=True, favorite_team_id=...`; тест `test_signed_in_person_takes_the_club_from_the_profile`
  подтверждает, что поле устройства у вошедшего игнорируется.
- `apps/matches/notifications.py` не переизобретает тумблеры/тихие часы/журнал — весь обход идёт через
  `Audience`/`PushRequest`/`deliver`/`was_delivered` из `delivery.py`, как и требовалось (парный модуль
  `fantasy/notifications.py` использует тот же контракт).
- `Audience.all_devices` действительно удалён вместе со всеми использованиями (`grep` по репозиторию —
  ноль вхождений `all_devices`/`everyone=`), тесты `delivery.py` переведены на `fans_of`/`watchers_of`/
  локальный `all_owners()`-хелпер.
- Контракт `/devices/` расширен аддитивно (`favorite_team: int | null`, `required=False`), `make schema`
  и Dart-модели (`device.dart`, `device_registration.dart`) перегенерированы в этом же дифе — соответствует
  CLAUDE.md.
- `_localized()`/`params_for()` корректно дают каждому языку своё название клуба и родительный падеж
  только для казахского; фолбэк на `FALLBACK_LANGUAGE="kk"` соответствует `push_events.py`.
- `owners_watching` (fantasy/notifications.py) идёт через `FantasyRoundMatch`, а не по номеру тура — учитывает
  перенесённые матчи, как и решение kickoff.
- Начисление очков и `ScoringRules` этап не трогает — проверка CLAUDE.md §11 неприменима, за пределами
  дифа.

## Вердикт

**Approve with comments.** Реализация аккуратно следует решениям kickoff, документирована по конвенции
репозитория, дедуп/аудитория/склонения/тихие часы переиспользованы через `delivery.py` без повторного
изобретения. Единственная реальная находка — потеря пуша «матч начался»/«матч закончился» при частичном
сбое `sync_matches` (Major) — не блокер по критичности данных (не портит очки/деньги), но напрямую бьёт
один из заявленных критериев приёмки этапа под реализуемым триггером (грязный источник, см. data-audit).
Рекомендую починить до мержа или осознанно принять как известный долг с тикетом — на усмотрение оркестратора
fix-loop.

Что проверено: весь диф этапа (перечень файлов выше) прочитан целиком; ruff/mypy/pytest/makemigrations
прогнаны локально и совпадают с заявленным в STAGES.md базлайном; критерии приёмки этапа сверены построчно
с тестами `test_matches_notifications.py`/`test_ingest_mappers.py::TestMatchChanges`/`test_devices_api.py`.
Не проверялось: живой рантайм (заменён смоуком оркестратора, `checks/stage-5-smoke.md`, вне скоупа
логик-онли pro-review); i18n-полнота (отдельный чекер `i18n-sweep`); мёртвый код (`Audience.all_devices` —
отдельный чекер `dead-code`, но выборочно проверен grep'ом выше).
