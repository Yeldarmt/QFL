# Dead code — QFL-W3, этап 5 «Экран „Таблица“»

База сравнения: `git diff ef19a4e -- mobile` + неотслеживаемые файлы (`git status --short`).

## Итог

**0 удалить / 0 под вопросом.** Переносы этапа (parseHexColor, _LoadFailure/_ScrollableStatus →
LoadFailureView/ScrollableStatus, CacheFirstLoad, configProvider → AsyncNotifierProvider, 18+ ключей
ARB, StandingsScreen/TeamScreen) не оставили сирот — все проверено grep'ом по `mobile/`, `flutter
analyze` (0 замечаний) и `flutter test` (все проходят, включая live-набор со skip без бэкенда).

## Проверенные переносы

| # | Что | Где было → где стало | Почему могло осиротеть | Как проверено | Уверенность |
|---|-----|----------------------|------------------------|----------------|-------------|
| 1 | `parseHexColor` | `core/widgets/club_monogram.dart` (приватный хвост файла, удалён) → `core/theme/hex_color.dart` | Диф вырезал функцию и тест из club_monogram/club_monogram_test | `grep -rn "parseHexColor" mobile` — 0 упоминаний в старом файле, 3 живых вызова (`club_monogram.dart:37`, `zone_legend.dart:39`, `standings_table.dart:105`) + тесты перенесены в `test/core/theme/hex_color_test.dart` целиком (не задвоены — старые в `club_monogram_test.dart` удалены тем же дифом) | высокая |
| 2 | `_LoadFailure` / `_ScrollableStatus` (приватные) | `features/matches/matches_screen.dart` → публичные `LoadFailureView`/`ScrollableStatus` в `core/widgets/` | Приватные классы вырезаны целиком тем же дифом | `grep -rn "_LoadFailure\|_ScrollableStatus" mobile` — 0 хитов нигде; `grep -rn "LoadFailureView\|ScrollableStatus" mobile` — используются в 3 экранах (`matches_screen.dart` ×2, `standings_screen.dart` ×2) | высокая |
| 3 | `CacheFirstLoad` (mixin) | `features/matches/matches_providers.dart` → `core/cache/cache_first_load.dart` | Определение мixin'а вырезано из старого файла тем же дифом | `grep -rn "CacheFirstLoad" mobile` — 0 в старом месте, `with CacheFirstLoad<...>` живёт в `matches_providers.dart` (Rounds/RoundMatches) и в новом `standings_providers.dart` (Standings) — примесь получила третьего потребителя, не осиротела | высокая |
| 4 | `configProvider`: `FutureProvider` → `AsyncNotifierProvider` | `core/config/config_provider.dart` | Смена конструктора провайдера могла оставить неиспользуемые импорты/функции политики повторов | Все импорты файла использованы (`dart:async` → `unawaited`, `api_exception` → `ApiException`, `cache_providers` → `responseCacheProvider`); `retryNetworkFailures` по-прежнему передаётся как `retry:` и покрыт тестами (`config_provider_test.dart:149-155`); `flutter analyze` — 0 замечаний | высокая |
| 5 | 20 новых ARB-ключей (standings*, form*, teamTitle, valueMissing) | `l10n/arb/app_{kk,ru,en}.arb` | Ключи могли быть добавлены про запас без чтения кодом | Скрипт по всем 75 ключам `app_ru.arb` (включая ключи прошлых этапов) — `grep -rl <key> lib` — **0 ключей без ссылок**; `teamTitle`/`valueMissing` изначально не находились узким grep'ом (искал только `l10n.<key>`), но подтверждены как `AppL10n.of(context).teamTitle`/`.valueMissing` в `team_screen.dart:19` и `standings_table.dart:278` | высокая |
| 6 | Ключи прошлых этапов (matches/calendar/nav и т.п.) | те же ARB-файлы | Рефакторинг экрана таблицы мог обнулить чей-то импорт локали | Тот же скрипт по всем 75 ключам — все использованы; `arb_completeness_test.dart` проходит (список намеренных межязыковых расхождений обновлён под новые ключи) | высокая |
| 7 | `ComingSoonView` | `features/standings/standings_screen.dart` (было) → убран из Standings | Экран таблицы переписан с заглушки — виджет мог остаться сиротой | `grep -rn "ComingSoonView" mobile` — используется в `leagues_screen.dart`, новом `teams/team_screen.dart` (стаб этапа 6) и `fantasy_screen.dart`; сам виджет `core/widgets/coming_soon_view.dart` не тронут этим дифом — осознанно оставлен, не сирота | высокая |
| 8 | `test/features/standings/standings_screen_test.dart` → `find.byType(ComingSoonView)` | новый тестовый файл | На первый взгляд странно: экран таблицы больше не рисует ComingSoonView | Тест проверяет не сам StandingsScreen, а переход по тапу на `TeamScreen` (заглушка этапа 6, роут `/teams/:id` уже заведён) — `TeamScreen` рисует `ComingSoonView` (`team_screen.dart:20`), это ожидаемое поведение, не сирота | высокая |

## Дополнительные проверки

- `flutter analyze` (very_good_analysis) — **0 замечаний**, unused_import/unused_element ловятся статически.
- `flutter test` — все тесты зелёные (live-набор пропущен штатно, требует поднятого бэкенда).
- Приватные классы `_LoadFailure`/`_ScrollableStatus` не оставлены нигде как мёртвые копии — удалены полностью тем же дифом, не только переименованы.

## Под вопросом

Нет пунктов под вопросом — все находки подтверждены статическим анализом и тестами.

## Осознанно оставлено

- `ComingSoonView` (`core/widgets/coming_soon_view.dart`) — общий виджет-заглушка, используется в `leagues_screen.dart`, `fantasy_screen.dart` и новом `teams/team_screen.dart` (клуб — заглушка до этапа 6, роут уже адресуем).
- `AppRoutes.teamPattern`/`AppRoutes.team()` — роут заведён на будущее (диплинк из пуша, неделя 7; ссылка с экрана матча, этап 7), уже используется из `StandingsScreen` — не мёртвый код, часть контракта навигации.
- `noAutomaticRetry` в `core/api/retry_policy.dart` — не тронут этим дифом, используется тремя провайдерами (`roundsProvider`, `roundMatchesProvider`, `standingsProvider`); не путать с `retryNetworkFailures`, который теперь передаётся в `configProvider` через `AsyncNotifierProvider`.
