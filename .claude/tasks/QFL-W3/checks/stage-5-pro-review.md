# pro-review — QFL-W3, этап 5 «Экран „Таблица“»

База: `git diff HEAD -- mobile` + untracked (`git status --short -- mobile`), т.е. рабочее дерево против `ef19a4e`.

Прочитано целиком: config_provider.dart, cache_first_load.dart, matches_providers.dart, matches_screen.dart,
standings_screen.dart, standings_providers.dart, standings/data/{standing_zones,standings_repository}.dart,
standings/widgets/{form_badges,standings_table,zone_legend}.dart, teams/team_screen.dart, app_router.dart,
app_routes.dart, app_colors.dart, club_monogram.dart, hex_color.dart, load_failure_view.dart, scrollable_status.dart,
все три ARB, все новые/изменённые тесты (config_provider_test, arb_completeness_test, club_monogram_test,
backend_smoke_test, standing_zones_test, standings_providers_test, standings_repository_test,
standings_screen_test, fixtures.dart).

Команды перепрогнаны: `flutter analyze` — 0 issues; `flutter test` — 130 passed, 1 skipped; `flutter test --run-skipped -t live` — 7 passed (бэкенд поднят, `/api/v1/config/` отвечает 200).

## Сводка

🔴 Critical: 0
🟠 Major: 1
🟡 Minor: 1
⚪ Nit: 1

## Находки

🟠 Major — mobile/lib/core/config/config_provider.dart:31-78 — `ConfigController` вручную дублирует только что вынесенный `CacheFirstLoad`
  Проблема: этот же этап выносит паттерн «кеш → данные сразу → сеть в фоне → `ref.mounted` → `state = AsyncData`» в общую примесь `core/cache/cache_first_load.dart` именно потому, что «туры и матчи тура грузятся одинаково, и разъехавшиеся копии этой логики означали бы, что плашка возраста данных на одном экране есть, а на другом нет» (комментарий в самом файле). Но `ConfigController` (тот же PR, тот же коммит) реализует буквально ту же последовательность операций вручную: `_readCache`/`_fetch`/`_refresh`/`build` дословно повторяют `readCache`/`fetch`/`refresh`/`loadCacheFirst` из `CacheFirstLoad`, только без обёртки `Cached<T>`. Это ровно случай «одинаковый паттерн реализован дважды» из рубрики дедупа. Технически возможно: `ResponseCache.read` уже возвращает `Cached<T>` (core/cache/response_cache.dart:19-38), `ConfigController` сам это получает и тут же разворачивает в `.value`, выбрасывая `fetchedAt`/`isStale`. Конкретный риск: следующий баг-фикс в кеш-first логике (например, в порядке `ref.mounted`/обработке исключений) будет применён в `RoundsController`/`RoundMatchesController`/`StandingsController` через мixin, а `ConfigController` тихо останется со старым поведением — ровно то расхождение, которое рефакторинг должен был предотвратить.
  Фикс: сделать состояние `ConfigController` — `Cached<Config>` и использовать `with CacheFirstLoad<Config>` как у `StandingsController`/`RoundsController`. Публичный `configProvider` тогда либо тоже становится `AsyncNotifierProvider<ConfigController, Cached<Config>>` (обновить `visibleRoundProvider`/`standingZonesProvider` и любые другие места на `.value?.value?...`), либо поверх него — тонкий derived-`Provider<AsyncValue<Config>>`, который разворачивает `Cached` для существующих потребителей. Возраст конфига по-прежнему нигде не показывается — `Cached.fetchedAt`/`isStale` просто не используются экраном, как и планировалось в комментарии.

🟡 Minor — mobile/lib/features/standings/widgets/standings_table.dart:96-135 vs 204-235 — непарная семантика строки таблицы
  Проблема: правая, прокручиваемая часть строки (`_StatsColumns`) явно оборачивает `InkWell` в `Semantics(label: row.team.name)`, чтобы скринридер озвучил показатели как одну именованную кнопку («иначе это был бы просто ряд чисел» — комментарий в коде). Левая, закреплённая часть той же логической строки (`_TeamColumn`, строки 96-135) такой обёртки не имеет: скринридер пройдёт по полоске зоны, месту, стрелке изменения места, монограмме и названию клуба как по отдельным элементам без общей метки кнопки. Обе части — один и тот же тап-таргет на один и тот же клуб, но с разным accessibility-поведением.
  Фикс: обернуть `InkWell` в `_TeamColumn` тем же паттерном — `Semantics(label: row.team.name, button: true, child: InkWell(...))`, либо (лучше) вынести общий `Semantics`-враппер в отдельный виджет и использовать в обеих колонках, раз уж строка физически разделена на два дерева ради закрепления.

⚪ Nit — mobile/test/support/fixtures.dart:71 — параметр `team_` (с подчёркиванием) в фикстуре `standing()`
  Проблема: имя оправдано (внутри функции нужно вызвать одноимённый top-level `team(id, name)` из этого же файла, и параметр `team` затенил бы его), но подчёркивание в конце идентификатора — редкий для кодовой базы стиль, режет глаз рядом с обычным `teamId`.
  Фикс: не блокирует; при желании — переименовать сам top-level `team()` в `teamShort()`/`teamRef()`, чтобы освободить имя `team` под параметр без конфликта.

## Проверено отдельно (без замечаний)

- Дедуп зон: `zoneForPosition` (по диапазону `position_from..position_to`, не по `Standing.zone`) существует в одном месте (`standing_zones.dart`) и используется и таблицей, и тестами; подтверждено живым тестом на реальном бэкенде, что коды зон в строке (`euro_cups`) и в справочнике (`champions_league`/`conference_league`) действительно расходятся — решение не читать `Standing.zone` оправдано данными, а не вкусом.
  См. `mobile/test/live/backend_smoke_test.dart:816-840` (реально прогнан, зелёный).
- Изменение границ зон без переустановки: `test/features/standings/standings_providers_test.dart` меняет ответ `/config/` на живом контейнере и ждёт, пока новые границы дойдут через `unawaited(_refresh())` — тест зелёный, поведение подтверждено, а не просто задекларировано.
- Офлайн: `standings_screen_test.dart` гоняет тот же кеш через «холодный старт» (`pumpWidget(SizedBox.shrink())` + новый `pumpApp` на той же `CacheDatabase`) и проверяет и таблицу из кеша с `DataAgeBanner`, и состояние «нет сети и нет кеша» с повтором — оба варианта зелёные.
- Тап по строке: реальный `context.push(AppRoutes.team(teamId))` на top-level роуте `/teams/:id` вне `StatefulShellRoute` (открывается поверх текущей вкладки, не ломая нижнюю навигацию); `TeamScreen` — заглушка `ComingSoonView` с адресуемым `teamId`; подтверждено тестом `тап по строке открывает клуб`.
- Дедуп `parseHexColor`/`LoadFailureView`/`ScrollableStatus`/`CacheFirstLoad` (кроме `ConfigController`, см. Major) — перенесены в `core/`, старые копии в `matches_screen.dart`/`club_monogram.dart` удалены, `grep` по кодовой базе не находит второй копии ни одной из этих сущностей.
- i18n: состав ключей kk/ru/en синхронен (`arb_completeness_test`), новые ключи описаны в шаблоне kk, `formLetterWin/Draw/Loss` и международные сокращения колонок корректно исключены из проверки «переведено, а не скопировано» с обоснованием в коде теста; нет захардкоженных пользовательских строк в новых виджетах.
- Хардкод цветов/типографики: новые `AppColors.win`/`draw` добавлены в палитру (не в виджет), выбраны в стороне от уже занятых зонами оттенков (комментарий со ссылкой на бэкенд-команду `setup_standing_zones.py`); дублей не найдено.
- `flutter analyze` (0), `flutter test` (130/1 skip) и `flutter test --run-skipped -t live` (7/7) реально перепрогнаны в этом ревью, а не приняты на слово.

## Вердикт

**Approve with comments.** Функционально этап закрывает все пять пунктов приёмки, и особенно сильно то, что расхождение кодов зон (`Standing.zone` vs `/config/`) не просто задекларировано решением, а зафиксировано живым тестом против реального бэкенда. Единственный пункт, который стоит поправить до мержа, — Major: `ConfigController` дублирует вручную ту самую примесь `CacheFirstLoad`, которую этот же этап выносит в `core/` как раз для того, чтобы не иметь двух копий одной логики загрузки.
