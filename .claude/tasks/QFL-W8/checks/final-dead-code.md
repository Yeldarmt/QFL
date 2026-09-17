# Dead code — финальный прогон, QFL-W8 (вся ветка)

База: `git diff d6d44cf...HEAD` (feature/QFL-W8-player-data, HEAD = d255310).
Область: то, что осиротело МЕЖДУ этапами 1–7 (постадийные прогоны `checks/stage-{2..7}-dead-code.md`
уже чисты на своих дифах — здесь не повторяю их находки, ищу разрывы на стыках).

## Результат: 0 удалить / 0 под вопросом

Ничего не осиротело между этапами. Проверены все места, названные в задании как вероятные
кандидаты, плюс собственный обход диффстата (94 файла, backend+mobile).

## Что проверено (и почему живо)

| # | Что смотрел | Где | Результат | Как проверено |
|---|---|---|---|---|
| 1 | `apps/fantasy/players.py`: `points_by_player`, `player_form`, `series_points`, `form_average`, `form_rounds` (введены этапом 3 без потребителя) | `backend/apps/fantasy/players.py` | Живы — потребитель появился этапом 5 (`price_list.py:68-69`), `form_rounds` — этапом 3 в `FantasySeries` и читается там же | grep по `backend/`, найдены вызовы из продакшен-кода (`price_list.py`), не только из тестов |
| 2 | `MatchEvent.DISMISSAL_TYPES` — сведение двух копий набора «удаление с поля» в одно определение (этап 4) | `backend/apps/matches/models.py:162`, было в `ingest/aggregation.py` и `scripts/audit_minutes.py` | Обе старые локальные копии физически удалены (в дифе `-DISMISSAL_TYPES = (...)` без замены), оба места переведены на `MatchEvent.DISMISSAL_TYPES` | `git diff` по трём файлам, grep по `DISMISSAL_TYPES` — один источник, 5 потребителей, ни одной старой локальной константы |
| 3 | `AvailabilitySerializer.status/origin`: `CharField` (этап 4) → `ChoiceField` (этап 6) — нет ли забытых `CharField`-артефактов или неиспользуемых импортов | `backend/apps/fantasy/serializers.py`, `backend/config/schema.py` | Чисто: оба поля — `ChoiceField`, `ENUM_NAME_OVERRIDES` резолвит оба набора, `source_status` осознанно остался `CharField` (задокументировано, витрина по нему не ветвится) | Чтение файла, `ruff check .` — 0 (поймал бы неиспользуемые импорты) |
| 4 | Тумблер «текущая/компактная» строка прайс-листа и проигравший вид (собран на kickoff этапа 7, удалён решением заказчика в этом же этапе) | mobile: ARB, `player_picker_sheet.dart` | Следов не осталось — ни ключей ARB, ни виджетов, ни упоминаний в коде | `grep -rniE "compact|toggle|тумблер|compare"` по `mobile/lib`, `mobile/test`, `mobile/integration_test`, `backend` — все совпадения относятся к push-тумблерам (другая фича, W7) и `compareTo`/`compare_digest` (сравнение значений, не UI-тумблер) |
| 5 | Осиротевший `pause()` в раннер-хелперах и комментарий про удалённый офлайн-сценарий (пойман stage-7-dead-code) | `mobile/integration_test/support/picker_flow.dart` | Подтверждено отсутствие: `pause(` по `mobile/integration_test` и `mobile/test` — 0 совпадений | grep по обеим директориям |
| 6 | ARB-ключи этапа 6 (23 новых) — не осиротели ли после решений этапа 7 (компактный вид, пункт 5 kickoff про `note`) | `mobile/lib/l10n/arb/app_{kk,ru,en}.arb` | Все использованы: `fantasyPickFormLabel`, `availabilityStatus*`, `availabilityOrigin*`, `fantasySort*`, `fantasyPickExpand/Collapse/FormChart/NoStats/MissesRound/InjuriesUnknown` — call-site в `player_picker_sheet.dart` и `enum_labels.dart`; два заимствования (`fantasyPickFormLabel`, `availabilityStatusSuspended`) осознанно занесены в исключения `arb_completeness_test.dart` (омонимия kk/ru) | grep каждого ключа по `mobile/lib`; `flutter analyze` — 0 (поймал бы неиспользуемые публичные геттеры l10n частично, но ключи проверены поимённо) |
| 7 | `mobile/test/support/fixtures.dart::emptyPriceShowcase`, `mobile/test/support/picker.dart::scrollPickerTo` — новые тестовые хелперы, не пережил ли один из них удалённый сценарий | `mobile/test/support/` | Оба используются в нескольких тестовых файлах (`player_pick_test.dart`, `transfers_and_chips_test.dart`, `share_flow_test.dart`, `squad_assembly_test.dart` через прямые поля) | grep по `mobile/test` |
| 8 | `integration_test/support/picker_flow.dart` (14 функций, весь файл новый в этапе 7) и `test_driver/integration_test.dart` | `mobile/integration_test/` | Все 14 функций имеют вызовы — либо из `player_picker_flow_test.dart`, либо друг из друга внутри файла (`waitForRows`, `waitForOrReport`, `prepareKazakhLaunch` вызываются на месте, первый грep их не поймал из-за фильтра «вне файла определения») | grep по всем 14 именам, включая вызовы внутри самого файла |
| 9 | `backend/apps/providers/capabilities.py::has_injuries`, `dto.py::assist_player_name`, `kff/parsers.py` — шов под травмы и имя ассистента | `backend/apps/providers/` | Живой шов, не мёртвый код: `has_injuries` во всех трёх наборах возможностей и читается `availability.py:60`; `assist_player_name` идёт `parsers → DTO → mappers → MatchEvent.source_assist_name` | Подтверждено заданием как намеренно оставленное; проверено что путь данных сквозной (grep по цепочке) |
| 10 | `ingest/alerts.py::UNRESOLVED_ASSIST`, `scripts/probe_source.py::match_payloads` | `backend/apps/ingest/`, `backend/scripts/` | `UNRESOLVED_ASSIST` шлётся из `mappers.py:629`, проверяется тремя тестами; `match_payloads` вызывается тремя аудит-скриптами (осознанно оставленными по условию задачи) | grep по обоим именам |
| 11 | `mobile/lib/api/export.dart` — три новых barrel-экспорта (`availability*`) | `mobile/lib/api/export.dart` | Не мёртвый реэкспорт: модели используются в `serializers`/`player_picker_sheet.dart` через сгенерированный клиент | Чтение дифа, grep потребителей |
| 12 | `PlayerPriceListView` → `views.APIView` (этап 5): не остался ли неиспользуемым `generics`/`StandingsLimitOffsetPagination` | `backend/apps/fantasy/views.py` | `generics` держится `LeagueStandingsView` (единственный `ListAPIView` в файле) | grep `class.*View`/`generics\.` в `views.py` |
| 13 | `docs/openapi.yaml` / Dart-клиент после смены `PlayerPriceListView` со списочной вьюхи на `Serializer` — не осталась ли старая обёртка пагинации (`PaginatedPlayerPriceList` и т.п.) в Dart-моделях | `mobile/lib/api/` | Не найдено — сгенерированный клиент не содержит такой модели | `find`/`grep` по `mobile/lib/api` на имена обёрток пагинации прайс-листа |
| 14 | Общая сеть: `ruff check . && ruff format --check .` (backend), `flutter analyze` (mobile) — оба ловят неиспользуемые импорты/переменные/приватные члены | весь репозиторий | 0 замечаний с обеих сторон | Прогнаны в контейнере `web` и локально во `mobile/` |

## Под вопросом
Пусто — все кандидаты, обозначенные в задании (шов ARB/тумблер, тестовые хелперы, скрипты
разового замера, символы этапа 3→5), подтверждены живыми или их отсутствие подтверждено grep'ом
за разумное время. Ничего не осталось непроверенным.

## Осознанно оставлено (не мёртвый код, хоть и похоже)
- `has_injuries` (`ProviderCapabilities`) и хранение `source_status`/`source_note`/`manual_note`/
  `source_assist_number`/`source_assist_name` — шов под приём травм и разбор спорных ассистов;
  решение зафиксировано в `STAGES.md` (гейт 2 этапа 4), приём травм — отдельная будущая работа.
- `backend/scripts/audit_assists.py`, `audit_assist_names.py`, `audit_minutes.py`,
  `verify_fantasy_round.py` — разовые скрипты замера, запускаются руками из `TEST-PLAN.md`
  (явное условие задачи, не проверял на «мёртвость»).
- `Sort.$valuesDefined` (сгенерированный Dart-enum) и часть значений `Sort`, не входящих в
  `_offered` в `player_picker_sheet.dart`, — контракт шире клиентского меню осознанно
  (зафиксировано ещё в `checks/stage-5-dead-code.md`, здесь не переоткрывал).
- Два заимствования в ARB (`fantasyPickFormLabel` → «Форма», `availabilityStatusSuspended` →
  «Дисквалификация») в списке исключений `arb_completeness_test.dart` — совпадение kk/ru
  подтверждено решением kickoff'а этапа 7, ждут подтверждения носителем (пункт 2 блока
  «Ожидают подтверждения» в `STAGES.md`), к мёртвому коду не относится.

## Итог для оркестратора
0 удалить / 0 под вопросом. Инвентаризация — 14 пунктов, все подтверждены живыми (см. таблицу).
