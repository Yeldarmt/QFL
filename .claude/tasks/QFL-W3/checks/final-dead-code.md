# Dead code — QFL-W3, финальный проход перед PR

База сравнения: `874c8c3` (до недели 3) → `6d2dc9f` (HEAD). 11 коммитов, 281 файл,
+33853/-144 (см. `git diff --stat 874c8c3...6d2dc9f`).

Этапы 3–7 уже прогнаны через `/stage-check` с чекером `dead-code` на своих дифах
(`.claude/tasks/QFL-W3/checks/stage-{3..7}-dead-code.md`) — их находки не переспрашиваю
с нуля, а **пере-проверяю на текущем HEAD**, плюс закрываю не покрытые ранее зоны:
контракт бэкенда этапа 1 (`e93c79b`), каркас этапа 2 (без отдельного dead-code-отчёта)
и два поздних коммита этапа 8 (`75a0579`, `6d2dc9f`), которые шли после последнего
per-stage прогона.

## Итог

**0 удалить / 0 под вопросом.**

Осиротевшего от этой задачи кода на HEAD не найдено. Все находки прежних этапов либо
уже сами собой закрылись фикс-лупом (перестали быть "под вопросом" — стали живыми),
либо остаются явными и подтверждёнными "осознанно оставлено".

## Что было "под вопросом"/"удалить" на промежуточных этапах — пере-проверено на HEAD

| # | Что | Прошлый вердикт (этап) | Текущее состояние на HEAD | Как проверено |
|---|-----|------------------------|----------------------------|----------------|
| 1 | `AppLanguage.ofSystem()` (`mobile/lib/core/l10n/app_language.dart:34`) | "удалить" (stage-3, снят на промежуточном срезе до коммита) | **Живой.** Вызывается в `mobile/lib/features/onboarding/language_prompt.dart:69` (плюс упомянут в комментарии на строке 103) | `grep -rn "ofSystem" mobile --include="*.dart"` → 2 живых места вне объявления; `git log -S"AppLanguage.ofSystem()" -- .../language_prompt.dart` показывает, что call-site вошёл тем же коммитом `232b40b`, что и финальная версия файла — вердикт stage-3 был снят по рабочему дереву до фикса |
| 2 | `lib/core/l10n/enum_labels.dart` (`MatchStatusLabel` и др.) | "под вопросом" (stage-3: на тот момент экраны были заглушками) | **Живой.** Используется в `form_badges.dart`, `player_screen.dart`, `squad_list.dart`, `match_header.dart`, `match_lineups.dart`, `match_timeline.dart`, `language_selector.dart`, `match_card.dart` — экраны матчей/состава/статуса, реализованные этапами 4–7 | `grep -rln "MatchStatusLabel\|PlayerPositionLabel\|MatchEventLabel\|FieldTypeLabel\|TournamentKindLabel\|\.label("  mobile/lib mobile/test` → 8 продакшн-файлов + тест |
| 3 | ARB-ключ `teamSquadTitle` | "под вопросом" (stage-6: строка объявлена, но не читалась) | **Ключ снят.** Отсутствует в `app_{kk,ru,en}.arb` на HEAD — не мёртвый код, а убранная строка | `grep -n "teamSquadTitle" mobile/lib/l10n/arb/*.arb` → 0 совпадений |

## Зоны, не покрытые прежними per-stage отчётами — проверено с нуля

### Этап 1 (`e93c79b`, контракт бэкенда под ответы API)

Полный диф прочитан построчно (`catalog/serializers.py`, `catalog/views.py`,
`matches/serializers.py`, `matches/services.py`, `matches/views.py`,
`standings/serializers.py`, `standings/views.py`, `config/middleware.py`,
`config/pagination.py`, `config/settings/dev.py`). Все новые символы имеют живые
call-site на HEAD:

| Символ | Где | Использование |
|---|---|---|
| `BlankAsNullChoiceField` | `catalog/serializers.py` | поле `field_type` в `StadiumSerializer` |
| `PlayerNameMixin` | `catalog/serializers.py` | база `PlayerSerializer` и `PlayerShortSerializer` |
| `PlayerShortSerializer` | `catalog/serializers.py` | `MatchDetailSerializer.get_players()` (`matches/serializers.py:106`) |
| `services.match_participants()` | `matches/services.py` | вызывается из `MatchDetailSerializer.get_players()` |
| `NullAwareSchemaMixin` | `config/pagination.py` | база `CreatedAtCursorPagination`/`KickoffCursorPagination` |
| `DevCorsMiddleware`, `DEV_CORS_ORIGINS` | `config/middleware.py`, `config/settings/dev.py` | подключены в `MIDDLEWARE` (`dev.py:22`), проверены `test_dev_access.py` (в т.ч. что в prod их нет) |
| `PlayerWithSeasonStatsSerializer` | `standings/serializers.py` | `PlayerViewSet.get_serializer_class()` при `action == "retrieve"` (`catalog/views.py`) — заменил старую ручную подмешку статистики во вьюхе, `PlayerSeasonStatsSerializer` при этом не осиротел (стал полем `season_stats` внутри нового сериализатора) |

Проверено также `ruff check . && ruff format --check .` (весь backend, докер-контейнер `web`) —
`All checks passed!`, `99 files already formatted` — 0 неиспользуемых импортов/переменных
во всём бэкенде, не только в дифе.

### Поздние коммиты этапа 8, вне последнего per-stage прогона

- **`75a0579`** (лента туров открывается на текущем туре) — `round_strip.dart`:
  `ListView.separated` заменён на `SingleChildScrollView` + `Row`. Убранные символы —
  стандартные виджеты Flutter (`ListView.separated`, `separatorBuilder`), не собственный
  код проекта; сиротить нечего. Тест `matches_screen_test.dart` расширен, старых
  вызовов не осталось.
- **`6d2dc9f`** (DoD недели) — `profile_screen.dart`: инлайн-строка `'$title · $season'`
  вынесена в ARB-ключ `leagueSeasonSummary`. Строка не была именованным символом —
  сиротить нечего; ключ живой (используется на этой же строке), присутствует во всех
  трёх ARB и проверен `stage-8-i18n-sweep.md`.

## Финальная сквозная проверка (весь `mobile/`, не только диф)

- `flutter analyze` (very_good_analysis, включает `unused_import`/`unused_element`/`unused_field`) → **No issues found!**
- Скрипт по всем 129 ключам `app_ru.arb`: для каждого ключа искал вхождение идентификатора
  как отдельного слова по всем `lib/**/*.dart` и `test/**/*.dart` (кроме сгенерированного
  `lib/l10n/`) → **0 ключей без совпадения**.
- Ассеты: `assets/fonts/Inter-Variable.ttf` подключён в `pubspec.yaml` (`flutter.fonts`);
  `web/sqlite3.wasm` и `web/drift_worker.js` адресуются строковыми путями из
  `lib/core/cache/cache_database.dart`; `web/icons/*.png` перечислены в `web/manifest.json`
  и `web/index.html` (`apple-touch-icon`); `web/favicon.png`/`web/manifest.json` подключены
  из `web/index.html`. Осиротевших файлов в `assets/`/`web/` не найдено.
- `docker compose exec -T web sh -c "ruff check . && ruff format --check ."` → **All checks passed!** (весь backend).

## Под вопросом

Пусто — на HEAD всё, что вызывало сомнение на промежуточных этапах, подтверждено
статически (живое использование) либо подтверждено удалённым (`teamSquadTitle`).

## Осознанно оставлено (задел под будущие недели, зафиксирован в `STAGES.md`)

- **`ComingSoonView`-заглушки табов Фэнтези и Лиг** (`features/fantasy/fantasy_screen.dart`,
  `features/leagues/leagues_screen.dart`) — неделя 6 (`STAGES.md:340`: «Фэнтези-экраны,
  „Моя команда“, очки, лиги — неделя 6; табы Фэнтези и Лиги остаются заглушками»).
- **`go_router`-инфраструктура под диплинки** (маршруты, адресуемые по паттерну,
  напр. `AppRoutes.team()`/`AppRoutes.match()`) — заложена под неделю 7
  (`STAGES.md:343`: «FCM, пуши, диплинки из пуша, шеринг картинкой — неделя 7
  (`go_router` закладывается сейчас)»); уже используется текущими экранами (не мёртвый
  код сейчас), просто рассчитана на переиспользование позже.
- **`min_app_version` в `/config/`** — поле контракта под force-update, который появится
  на неделе 7 вместе с Firebase Analytics/Sentry (`STAGES.md:344`); клиент его пока не
  читает, но это объявленный на будущее контракт, а не осиротевшее поле этой задачи.
- **`AppLanguage.ofSystem()`, `enum_labels.dart`** — см. таблицу выше: были под вопросом
  на промежуточных срезах, на HEAD оба используются продакшн-кодом; оставлены как живые,
  не как задел.
- Прочие пункты "осознанно оставлено" из per-stage отчётов (`ClubMonogram`/`parseHexColor`
  на этапе 3, `RecordingAdapter` рядом с `FakeBackend`, `retryNetworkFailures`/`noAutomaticRetry`,
  `AppColors.yellowCard`, `Player.country_name`/`countries.py`, `TeamSerializer.stadium` и др.) —
  без изменений, остаются в силе на HEAD; не пере-цитирую построчно, см. исходные отчёты
  `stage-{3,4,5,6,7}-dead-code.md`.

## Не проверялось / вне области

- `landing/` — этой неделей не менялся (диф `874c8c3...6d2dc9f` не затрагивает `landing/`).
- Сгенерированное — не трогал по инструкции: `mobile/lib/api/**`, `*.g.dart`, `*.freezed.dart`,
  `mobile/lib/l10n/app_l10n*.dart`.
- `mobile/pubspec.lock` — не аудит зависимостей (это зона `deps-audit`, не `dead-code`).
