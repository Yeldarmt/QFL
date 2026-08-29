# i18n-sweep — QFL-W3, этап 6 («Клуб, состав, карточка игрока»)

База сравнения: `git diff 119d153` (рабочее дерево + untracked; `119d153` уже HEAD, коммитов после него нет).
Механизм — из `.claude/pipeline.config.md` (`i18n`): mobile ARB `mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb`, шаблон kk (`mobile/l10n.yaml`); backend — явные поля `name_kk/name_ru/name_en`, НЕ modeltranslation.

Область: `mobile/lib/features/catalog/**` (новое), `mobile/lib/features/standings/standings_screen.dart`, `mobile/lib/core/router/{app_router,app_routes}.dart`, `mobile/lib/core/widgets/data_age_banner.dart` (переезд без изменений), ARB-словари, `backend/apps/catalog/{serializers.py,countries.py}`, `backend/apps/providers/mock.py`. Исключены как сгенерированные: `mobile/lib/api/**`, `mobile/lib/l10n/app_l10n*.dart`.

## Находки

Хардкода пользовательской копии, неполных локалей, динамических ключей и ручной плюрализации в дифе этапа не найдено. Одна находка низкой значимости по классу «склейка»:

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| 1 | `_Fact` на экране клуба склеивает готовые локализованные `label` и `value` в одну строку через хардкод-разделитель `'$label: $value'` (двоеточие не из ARB и не настраивается по языку), тогда как почти тот же виджет `_Fact` на экране игрока в этом же этапе рендерит `label`/`value` двумя раздельными `Text` без пунктуации — два разных решения одной задачи в одном PR | `mobile/lib/features/catalog/team_screen.dart:171` (виджет `_Fact`, вызовы `label: l10n.teamCity` / `l10n.teamFounded` на строках 143, 146) | склейка | Низкий риск (kk/ru/en все используют разделитель «label: value»), но для единообразия — привести `_Fact` в team_screen.dart к раскладке `_Fact` из player_screen.dart (Row из двух `Text`, без хардкод-разделителя), либо явно задокументировать двоеточие как типографику, а не текст (по аналогии с комментарием у `valueMissing`) |

Дополнительно проверено и явных нарушений не обнаружено:
- `mobile/lib/features/catalog/{team_screen,player_screen}.dart`, `widgets/{club_logo,squad_list,team_list,season_stats_table}.dart` — вся пользовательская копия идёт через `AppL10n.of(context)` / `l10n.*`, литералов кириллицей/латиницей на экране нет (grep по кириллице и казахским глифам в исходниках виджетов — пусто).
- `standings_screen.dart` (новый режим «Клубы» и `SegmentedButton`) — обе подписи табов (`standingsSegmentTable`, `standingsSegmentClubs`) из ARB.
- `core/l10n/enum_labels.dart` (`PlayerPositionLabel`, переиспользован для `playerPosition`) — явный `switch`, не динамическая склейка ключа; незнакомый код падает в `l10n.unknownCode`, а не теряется молча.
- `DataAgeBanner` (просто переехал из `features/matches/widgets/` в `core/widgets/`, без изменения кода) — `formatTime(fetchedAt, l10n.localeName)` по-прежнему получает локаль явным аргументом.
- `backend/apps/catalog/countries.py` — справочник 250 стран × 3 языка (`kk/ru/en`) для `country_name`: это данные, а не интерфейсная копия, и он не подменяет ARB (та же граница, что у `name_kk/name_ru/name_en` в моделях). Фолбэк `_FALLBACK_LANGUAGE = "ru"` согласован с `FALLBACK_NAME_FIELD = "name_ru"` в `apps/models_base.py` — то же правило фолбэка, не отдельная копия логики.
- `backend/apps/catalog/serializers.py` (`get_country_name`) и `backend/apps/providers/mock.py` (`ProviderPageMissingError`) — правки не добавляют и не трогают пользовательскую копию; текст исключения — для разработчика/лога, не для экрана (правило «не флагать» применено).

## Языки

Все 27 новых ключей добавлены синхронно во все три файла, состав ключей идентичен (сверено программно: `keysOf(app_kk) == keysOf(app_ru) == keysOf(app_en)`), лишних неиспользуемых ключей не найдено:

`standingsSegmentTable, standingsSegmentClubs, teamsEmptyTitle, teamsEmptyBody, teamCity, teamFounded, teamSquadTitle, squadEmptyTitle, squadEmptyBody, playerTitle, playerLegionnaire, playerCitizenship, playerJerseyNumber, playerPosition, playerSeasonStatsTitle, playerNoStatsTitle, playerNoStatsBody, statAppearances, statStarts, statMinutes, statGoals, statAssists, statPenaltiesScored, statYellowCards, statRedCards, statCleanSheets, statGoalsConceded`

- kk: +27 ключей, у каждого есть `@ключ.description` (шаблонная локаль, требование теста `arb_completeness_test.dart`).
- ru: +27 ключей, переведены (не скопированы с kk) — кроме `playerLegionnaire` = «Легионер» в обеих локалях, это заимствование, а не пропуск перевода; explicit-исключение уже добавлено в `arb_completeness_test.dart:120` тем же этапом.
- en: +27 ключей, переведены.
- Расхождений («ключ есть не везде» или «ключ висит неиспользуемым») не найдено.
- Глиф-чек: новые kk-строки естественно используют казахские буквы (ә ғ қ ң ө ұ ү і встречаются; һ в новых ключах не встретился, что нормально — она реже других в бытовой лексике и не является требованием на каждый ключ).

## Осознанно не переводится

- `Player.name_kk` пуст у всех 454 игроков, в казахском интерфейсе показывается `name` (русская форма) — решение заказчика от 2026-08-29 (зафиксировано и в коде: `serializers.py` docstring `PlayerNameMixin`, и в `player_screen.dart` docstring `_Profile`). Не находка.
- `country_name` локализуется на бэкенде через `backend/apps/catalog/countries.py`, а не через ARB клиента — намеренная граница «данные vs интерфейсная копия», та же, что у названий клубов.
- Даты рождения, рост, вес, стадион и фирменный цвет клуба не выводятся в новых экранах вообще (пусто у источника) — это отсутствие данных, а не текста для перевода.

## Итог

Диф этапа 6 чист по правилам i18n-sweep. Единственная находка (склейка `label: value`) — рекомендация по консистентности, не блокер.
