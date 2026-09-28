# QFL-W12 — dead-code, финальный прогон всей ветки

Область: `git diff a87ef53 -- . ':!.claude'` (вся ветка `feature/QFL-W12-club-battle-phases-xp`,
11 коммитов от точки ветвления до HEAD, 124 изменённых файла). Каждый из семи этапов недели
уже прошёл свой dead-code чекер с 0 находками (`checks/stage-{1..7}-dead-code.md`) — там в
дифе был виден только последний этап. Здесь целенаправленно искался мёртвый код, который
проявляется ИМЕННО НА СТЫКЕ этапов: символ, который добавил ранний этап, а более поздний этап
той же недели заменил его потребителя, не тронув сам символ, — то есть локальный чекер раннего
этапа видел только «добавление» и не мог знать, что вызывающая сторона исчезнет позже.

## Итог: 0 удалить / 0 под вопросом

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | находок нет | — | — | — | — |

## Что проверено прицельно

### 1. `apple.py` / `jwks.py` (вынос общей части JWKS, этап 6)

Вынос кеша, выбора по `kid` и ограничителя перечитывания в `jwks.py` сделан ОДНИМ коммитом
(`c86a394`) вместе с правкой `apple.py`: старые `_public_key_for`, `_find_key`, `_may_refresh`,
`_jwks`, `_JWKS_CACHE_KEY`, `_JWKS_REFRESH_LOCK` и импорты `httpx`/`django.core.cache` в
`apple.py` удалены в том же дифе, что добавил `jwks.py`.

- Проверено: полный `cat backend/apps/accounts/apple.py` — ни одного из старых приватных имён
  не осталось; `grep -rn "_public_key_for\|_JWKS_CACHE_KEY\|_JWKS_REFRESH_LOCK" backend/` — 0
  хитов по всему бэкенду.
- `telegram.py` подтверждённо использует тот же `jwks.public_key_for`/`JwksSource`
  (`grep -n "from apps.accounts.jwks" backend/apps/accounts/{apple,telegram}.py` — оба
  импортируют). Осиротевших остатков нет — рефактор стыка чист.

### 2. Backend-символы этапов 1–2 (заморозка болельщика, битва клубов в календаре), потенциально заменённые этапами 3–7

Прослежена полная эволюция `git log -p a87ef53..HEAD` по каждому из: `models.py`, `battle.py`,
`leagues.py`, `rounds.py`, `schedule.py`, `serializers.py`, `views.py`, `urls.py`, `tasks.py`,
`levels.py`, `admin.py`, `seed_fantasy_rivals.py`.

- `FantasyRoundFan` (этап 1, модель снимка болельщика) — жив: `models.py`, `admin.py`
  (`FantasyRoundFanAdmin`), `leagues.freeze_fan_clubs`, `battle.fan_club_of`, три файла тестов.
- `leagues.freeze_fan_clubs` (этап 1) — жив: вызывается из `schedule._lock_round` (этап 1) И
  из `seed_fantasy_rivals._freeze_fans` (этап 7, флаг `--freeze-fans`) — межэтапная связь
  подтверждена, не разорвана. `grep -rn "freeze_fan_clubs" backend/` — 4 живых места.
- `battle.fan_club_of` (этап 2) — вызывается внутри `battle.round_battle` в том же файле
  (`battle.py:161`); `grep -rn "fan_club_of" backend/` вне файла определения даёт 0 —
  ожидаемо, это внутренний helper модуля, не публичный экспорт, и его единственный
  вызывающий жив.
- `rounds._average` переименован в публичный `rounds.average_points` ВНУТРИ коммита этапа 2
  (`08da19f`) одновременно с добавлением второго потребителя — `battle._side` (этап 2).
  Старое имя нигде не осталось: `grep -rn "_average\b" backend/apps/fantasy` — 0 хитов, только
  `average_points`.
- `leagues.phases_of`/`phase_of` (этап 4, фазы рейтинга) — используются в
  `serializers.FantasySeriesSerializer.get_phases` и `views.LeagueStandingsView._phase`.
- `levels.level_of`/`level_for`/`total_points_of` (этап 5, XP) — используются в
  `accounts/serializers.py:MeSerializer.get_level` и в `test_fantasy_levels.py`.
- Squad-сборка `seed_fantasy_rivals._build_squad`: старое `squad.starters[0]` для вице-капитана
  заменено на `squad.vice_captain_id` В ТОМ ЖЕ коммите (`d98e9fe`, этап 7) — старой ссылки не
  осталось, дубля нет.
- Сверены остальные новые публичные символы бэкенда этапов 1–7 (`phases_of`, `phase_of`,
  `round_battle`, `battle.standings`, `_account_for`, `_verified_kz_phone`,
  `sign_in_with_telegram`, `verify_id_token`, `AccountLevelSerializer`, `FantasyPhaseSerializer`,
  `ClubBattleRowSerializer`, `RoundClubBattleSerializer`) — у каждого ≥1 живой вызов в
  `backend/apps` или `backend/tests` (`grep -rln` по каждому имени).
- Настройки `QFL_TELEGRAM_*` (`base.py`) и поля `/config/` (`telegram_client_id`,
  `telegram_sign_in_platforms`) — все читаются (`api_views.py`, мобильный
  `config_provider.dart`).

### 3. Mobile-символы: замена реализации внутри той же недели

- `RoundStrip` (существовал до этой недели) при добавлении общего `ChipStrip` на этапе 4
  (`51e051e`) полностью переписан на обёртку В ТОМ ЖЕ коммите: `_RoundStripState`,
  `_scrollToSelectedAfterFrame`, `_chipKeys` удалены целиком из `round_strip.dart`, ничего не
  оставлено висеть до следующего этапа.
- `form_badges.dart` (`_Result`, `_Badge` — рисовали форму клуба) заменены на общие
  `MatchResult`/`ResultBadge` из `core/football/match_result.dart` и
  `core/widgets/result_badge.dart` — оба общих файла появились этапом 3 (`870faa8`), а замена
  в `form_badges.dart` сделана ТЕМ ЖЕ коммитом. Старые `_Result`/`_Badge` удалены полностью,
  `grep -rn "_Result\b\|class _Badge" mobile/lib` — 0 хитов.
- `match_header.dart` (`_Score`) аналогично переведён на общий `ScoreText` тем же коммитом
  `870faa8` — ручная склейка `matchScore`/`valueMissing` убрана, дубля не осталось.
- Правка user-review `9d4a60d` (этап 3) убрала чтение `club.shortName` в
  `club_battle_table.dart` и `club_meeting_row.dart` (перешли на `club.name`: короткое имя
  оказалось латинским кодом источника, в казахском интерфейсе выглядело неуместно). Поле
  `shortName` — не новое этой недели (генерируемая модель `Team`/`TeamShort` из OpenAPI) и
  остаётся живым: `mobile/lib/features/fantasy/data/round_opponent_label.dart:18` продолжает
  его читать. Не мёртвый код, а «осознанно оставлено» — пре-существующее поле контракта с
  другим потребителем, просто у этого конкретного экрана отобрали одно из применений.
- `AccountLevel.name` (сгенерированное поле контракта, этап 5) — на этапе «название ступени
  переключается вместе с языком» (`cac94c8`) `profile_screen.dart` перестал использовать
  готовое `level.name` и вместо этого сам собирает подпись из `nameKk`/`nameRu`/`nameEn` через
  `AppLanguage.pickName` (чтобы смена языка работала без похода в сеть — `meProvider` не
  кеширует и не перезапрашивает по языку). Поле `name` при этом остаётся частью
  DRF-контракта: `backend/apps/accounts/serializers.py:93` продолжает его отдавать
  (`source="level.name"`), это публичный API, а не осиротевший символ — конкретно этот клиент
  просто выбрал не использовать одно из полей ответа по продуманной причине, задокументированной
  в самом коммите. Отнесено в «осознанно оставлено».
- Сверены остальные новые файлы mobile-ядра и фичи (`chip_strip.dart`, `score_text.dart`,
  `result_badge.dart`, `match_result.dart`, `phase_switch.dart`, `club_battle_providers.dart`,
  `club_battle_screen.dart`, `club_battle_repository.dart`, `data/club_battle.dart`,
  `telegram_auth.dart`) — у каждого есть потребитель за пределами своего файла
  (`grep -rln` по имени класса/функции в `mobile/lib`).
- `integration_test/support/home_flow.dart`: хелпер `goBack` перенесён в `picker_flow.dart`
  этим же коммитом (`d98e9fe`, этап 7); оба вызывающих теста импортируют новое место — старой
  ссылки не осталось (`grep -rn "goBack" mobile/integration_test`).

### 4. Ключи ARB (25 новых ключей недели)

`git diff a87ef53 HEAD -- mobile/lib/l10n/arb/app_{kk,ru,en}.arb` — набор новых ключей
идентичен во всех трёх языках (расхождений kk/ru/en нет): `signInOr`, `signInWithTelegram`,
`signInTelegramFailed`, `errorTelegramTokenInvalid` (этап 6); `leaguePhaseWholeSeries`,
`leaguePhaseRounds` (этап 4); 15 ключей `clubBattle*` (этап 3, одним коммитом `870faa8`);
`profileLevelPoints`, `profileLevelToNext`, `profileLevelTop` (этап 5).

Для каждого — `grep -rl "<ключ>" mobile/lib`, исключая `.arb` и сгенерированные
`app_localizations*.dart`: у всех 25 — от 1 до 3 живых использований. Дополнительно прогнан
`git log -p a87ef53..HEAD -- mobile/lib/**/*.dart`, отфильтрованный по всем 25 именам на
удалённых строках (`^-.*<ключ>`) — 0 совпадений: ни один ключ недели не появлялся и не исчезал
из `.dart`-кода в течение недели, то есть переписывания «использовалось на раннем этапе, потом
убрано поздним» не произошло ни разу. Проверена и динамическая склейка (шаблонные строки,
switch по enum, генерирующий имя ключа) в `features/fantasy`, `features/leagues`,
`features/profile` — не найдена, все обращения статические (`l10n.<key>`).

Внешне похожие на дубль `clubBattleTitle` (3 места использования) и пара
`profileLevelTop`/`profileLevelToNext` (обе в одном файле) проверены отдельно — оба случая
законные (разные точки входа на один экран; взаимоисключающие ветки «верхняя ступень» vs
«есть следующая»), не сироты.

### 5. Тестовые фикстуры/хелперы

`mobile/test/support/fixtures.dart` менялся 4 коммитами недели (`c86a394`, `cac94c8`,
`3880ab7`, `51e051e`) — добавлял `config()`-поля Telegram, `accountLevel()`, `me()`,
`fantasySeries()`/`fantasyPhase()`. Проверены все 25 файлов, тронутых в `mobile/test` и
`mobile/integration_test` за неделю.

- Локальные `_series()`/`_me()`-билдеры в 10 файлах (`home_screen_test.dart`,
  `player_panel_test.dart`, `player_pick_test.dart`, `points_screen_test.dart`,
  `transfers_and_chips_test.dart`, `push_settings_test.dart`, `share_flow_test.dart`,
  `favorite_club_test.dart`, `leagues_test.dart`, `sign_in_test.dart`) заменены на общие
  `fantasySeries()`/`me()` В ТОМ ЖЕ коммите, что ввёл обобщённую версию (`51e051e` и `3880ab7`
  соответственно) — построчным дифом каждого файла подтверждено: обобщение закрыто в момент
  введения, ничего не осталось висеть до более позднего этапа.
- Подтверждено: `grep -rn "Map<String, Object?> _me(" mobile/test mobile/integration_test` —
  0 хитов; локальных дублей тела профиля не осталось.
- `club_battle_test.dart` (юнит-тест модели, локальные `meeting()`/`battle()`/`row()` строят
  Dart-объекты) и `club_battle_screen_test.dart` (виджет-тест, локальные
  `_side()`/`_meeting()`/`_battle()`/`_row()` строят JSON для `FakeBackend`) похожи по форме
  полей, но это разные слои (объект vs JSON-контракт) в разных файлах — не дубль. Общей
  JSON-фикстуры битвы клубов в `fixtures.dart` ни один этап недели не завёл
  (`grep -n "battle\|Battle" mobile/test/support/fixtures.dart` — 0 хитов), поэтому заменять
  локальные билдеры не на что.
- `mobile/test/fixtures/config.json`: добавление `telegram_client_id`/`telegram_sign_in_platforms`
  чисто аддитивное, сверено с `app_config.dart` и `config_provider_test.dart` — ни одно поле не
  переименовано и не вытеснено в течение недели.

### 6. Общая сеть подтверждения

- `docker compose exec -T web ruff check .` — сигнал по неиспользуемым импортам/именам в
  пределах файла (F4xx/F8xx) — не заменяет ручную проверку кросс-файловых публичных символов,
  но исключает более грубый класс сиротства.
- `flutter analyze` (very_good_analysis) — та же роль на мобильной стороне.
- Оба использованы как дополнительный сигнал, не как единственное доказательство: каждая
  находка выше подтверждена явным `grep`/`git log`, а не только чистотой линтера.

## Осознанно оставлено

- **`club.shortName`** (генерируемая модель `Team`/`TeamShort`) — перестал читаться в двух
  виджетах битвы клубов правкой `9d4a60d`, но остаётся публичным полем контракта и живым
  потребителем (`round_opponent_label.dart`). Не трогать.
- **`AccountLevel.name`** (генерируемое поле контракта `/me/`) — клиент профиля с `cac94c8`
  вместо него сам собирает подпись из трёх языковых полей ради мгновенной смены языка без
  сети; поле остаётся в контракте и сериализаторе бэкенда как задокументированное решение, не
  как забытый остаток.
- **Четырёхкратное дублирование правила мест «1, 1, 3»** (`recalculation._ranks`,
  `leagues.standings`, `leagues._ahead`, `battle._placed` — добавлено этапом 2) — это известное
  дублирование логики, а не мёртвый код: все четыре места живые и вызываются, само
  дублирование зафиксировано в `STAGES.md` как отдельный пункт будущего dedup-пасса, вне
  мандата dead-code.
- **Отчёты `checks/stage-N-*.md` эпохи этапов** — документация, не код, исключены из проверки
  по условию задачи.

## Не проверялось / ограничения

- Полный `mypy --strict` и `pytest`/`flutter test` не гонялись в рамках этого прохода — это
  зона `pro-review`/CI, не dead-code; в качестве сигнала использованы только `ruff` и
  `flutter analyze`.
- iOS-специфичные файлы сборки (`Podfile`, `Debug.xcconfig`, `Release.xcconfig`,
  `AndroidManifest.xml`) не разбирались на предмет неиспользуемых записей — это конфигурация
  сборки, а не код с call-site в смысле методологии дед-кода.
