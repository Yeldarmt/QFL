# Dead code — QFL-W6, весь бранч (`git diff 8d121af..HEAD`)

Область: `mobile/` (Flutter/Dart), 136 файлов, +16809/-216, 8 этапов. Бэкенд в этом дифе тронут только дев-фикстурами — вне области.

Независимое подтверждение:
- `flutter analyze` → **0 issues** (совпадает с baseline из pipeline.config.md).
- `flutter test` → **422 passed** (совпадает с ожиданием задачи).
- Обе команды покрывают в том числе `dead_code`/`unused_element`/`unused_import` (very_good_analysis) — это отдельный сигнал в пользу отчёта, а не замена ручной проверки на осиротевшие символы (analyze не ловит «публичный символ без вызывающих» через файлы, если импорт всё ещё где-то есть, и не ловит осиротевшие ARB-ключи/ассеты вовсе).

## Находки (удалить)

Нет. За весь бранч не подтверждено ни одного осиротевшего символа, файла, ключа локали или недостижимой ветки.

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | — | — | — | — | — |

## Три подозрения из плана задачи — результат

1. **Осиротевшие ключи ARB.** 340 ключей, идентичный набор во всех трёх локалях (`app_kk.arb`/`app_ru.arb`/`app_en.arb` — diff множеств ключей пуст). Скрипт по всем `lib/**/*.dart` и `test/**/*.dart`, **исключая сгенерированные `lib/l10n/app_l10n*.dart`** (по условию задачи ссылка оттуда не считается потребителем), искал `\.<key>\b` — 0 кандидатов без потребителя. Отдельно сверены 30 ключей `error*` из `core/l10n/error_labels.dart` (реестр по доменным кодам бэкенда, зона риска из плана) — 1:1 соответствие ключей ARB и веток `switch (code)`, лишних нет. `comingSoonTitle`/`comingSoonBody` (принадлежали удалённому `ComingSoonView`) в ARB уже отсутствуют — вычищены в том же дифе, вторичного мусора нет.
2. **Неиспользуемые модели API — по условию НЕ находка, но масштаб отдельным списком** (см. ниже). Также проверены точечно новые поля контракта, добавленные веткой: `FantasySeries.rounds`, `MyTeam.transferBaseline`, `RoundPoints.reckoning`, плюс новые модели `Reckoning`/`Substitution` — все имеют реальных потребителей в `lib/features/` и тестах, не просто в `lib/api/`.
3. **`ComingSoonView`.** `grep -rn "ComingSoonView|coming_soon_view" lib test` → 0 совпадений. Файл удалён, роут `fantasy` ведёт на настоящий `FantasyScreen`, `app_router.dart`/`app_shell.dart` не содержат ссылок. Следов не осталось.

## Отдельно проверенные классы находок (из истории задачи)

- **`app_routes.dart`** (этот файл трижды давал находки в прошлом): все новые члены — `start`, `fantasyPoints`, `leaguesJoin`, `league()`, `leagueTeamPoints()`, `signIn` — имеют ≥1 реальный вызов `AppRoutes.<member>` вне объявления. `leaguesJoin` намеренно не имеет constant-аналога для `join/:code` (диплинк собирается снаружи через `AppConfig.inviteLinkBase`) — задокументировано в самом файле как решённый ранее паттерн находки, подтверждено: константы `join/:code` в коде и не ожидалось.
- **Riverpod-провайдеры** — все ~23 провайдера, добавленных веткой (`tokenStoreProvider`, `sessionProvider`, `unsavedChangesProvider`, `myTeamProvider`, `fantasySeriesProvider`, `seriesBudgetProvider`, `pricesProvider`, `priceCatalogProvider`, `roundPointsProvider`, `liveRoundPointsProvider`, `squadAssemblyProvider`, `squadDraftProvider`, `draftBudgetLeftProvider`, `transferPreviewProvider`, `myLeaguesProvider`, `leagueTableProvider`, `meProvider`, `signInProvider` и репозиторные `*RepositoryProvider`) — у каждого найден минимум один `ref.read/watch` за пределами файла определения.
- **Поля DTO / параметры конструкторов «на будущее»**: `Money.tenths`, `TransferPreview.{transfers,cost,freeLeft}`, `SquadLayout.{starters,bench,isInherited,captainId,viceCaptainId}`, `MyTeam.transferBaseline`, `SquadAssembly.*`, `LeagueTable.*`, `PlayerBreakdown.*` — у каждого поля есть чтение в продакшн-коде (виджеты/провайдеры), не только в тестах.
- **Недостижимые ветки `switch` по enum контракта** (`enum_labels.dart`, `error_labels.dart`, `pick_refusal_label.dart`, `squad_problem_label.dart`) — все `switch` исчерпывающие без дублирующихся кейсов; Dart аналайзер репортует недостижимый/дублирующийся `case` по перечислению как ошибку компиляции — `flutter analyze` чист, что дополнительно подтверждает отсутствие такого класса дефекта.
- **Недостижимый хвост после добавленного `return`/`throw`** — просмотрены все изменённые (не только добавленные) файлы диффа: `api_client.dart`, `api_exception.dart`, `api_providers.dart`, `app_config.dart`, `config_provider.dart`, `positions.dart`, `enum_labels.dart`, `app_router.dart`, `app_shell.dart`, `app_theme.dart`, `app_spacing.dart`, `time_providers.dart`, `load_failure_view.dart`, `scrollable_status.dart`, `catalog_providers.dart`, `player_screen.dart`, `team_screen.dart`, `team_list.dart`, `fantasy_screen.dart`, `leagues_screen.dart`, `matches_screen.dart`, `profile_screen.dart`, `standings_table.dart` — все диффы аддитивны или являются прямой заменой реализации без изменения потока управления; хвостов не найдено.
- **Переименования (`git diff --name-status` показал `R088`/`R091`)**: `features/catalog/widgets/club_logo.dart → core/widgets/club_logo.dart`, `features/matches/widgets/round_strip.dart → core/widgets/round_strip.dart`. Grep по старым путям импорта — 0 совпадений. `clubLogosEnabledProvider` при этом переехал из `catalog_providers.dart` (11 удалённых строк в дифе) в `core/config/config_provider.dart` и корректно импортируется новым `club_logo.dart` — это перенос, а не потеря.
- **`AssemblyField` vs `SquadField`** (похожие имена, риск дублирования/сироты): оба живые и представляют два состояния одного экрана — `fantasy_screen.dart` рендерит `AssemblyField`, пока состав не полон, и `SquadField`, когда состав уже расставлен.
- **`PlayerPickerSheet`/`ChipsSheet`**: публичных классов с такими именами нет — виджеты приватные (`_PlayerPickerSheet`-эквивалент, `_ChipsSheet`), наружу торчат функции `showPlayerPicker`/`showChipsSheet`, обе вызываются из `fantasy_screen.dart`. Не находка, просто другой паттерн экспорта.
- **Манифесты/ассеты**: `AndroidManifest.xml`/`Info.plist` — только аддитивная схема диплинка `qfl://`, без удалений. `pubspec.yaml` — добавлен `flutter_secure_storage`, используется в `token_store.dart`. Ассетов (картинки/шрифты) бранч не менял вовсе — вне области.

## Масштаб: генерируемые модели API без потребителей (НЕ находка, справочно)

7 из 62 моделей в `mobile/lib/api/models/` не встречаются за пределами `lib/api/` (не в `lib/features/`, не в тестах) — контракт шире экранов, ожидаемо для `make gen-api`:

- `ApiError` (`api_error.dart`)
- `AppleSignIn` (`apple_sign_in.dart`) — используется в `api/clients/v1_client.dart`
- `FantasySeriesStatusEnum` (`fantasy_series_status_enum.dart`) — поле `fantasy_series.dart`
- `LanguageEnum` (`language_enum.dart`) — поле `me.dart`/`patched_me.dart`
- `PaginatedPlayerList` (`paginated_player_list.dart`) — используется в `api/clients/v1_client.dart`
- `Tournament` (`tournament.dart`) — поле `config.dart`
- `TransferOutcome` (`transfer_outcome.dart`) — поле `squad_updated.dart`

Все 7 подтверждены как часть контракта (используются другими сгенерированными моделями/клиентом), не изолированный мусор.

## Осознанно оставлено

- 7 генерируемых моделей API без потребителя в экранах (список выше) — контракт `make gen-api` шире реализованных экранов по построению, не мёртвый код.
- `AppRoutes.leaguesJoin` без парного полного пути к `join/:code` — намеренно, задокументировано в самом файле как ранее найденный и закрытый паттерн.
- Deep-link intent-filter/`CFBundleURLTypes` без `BROWSABLE`/Universal Links — намеренно (нет домена и Apple Team ID), задокументировано как временное решение до недели 7.

## Под вопросом

Нет пунктов, оставшихся неподтверждёнными. Все проверки (grep по монорепо, парность ключей ARB по локалям, реестр доменных кодов, барреллы `api/export.dart`, вызовы `ref.read/watch`, компиляторная проверка исчерпаемости `switch`) доведены до результата.
