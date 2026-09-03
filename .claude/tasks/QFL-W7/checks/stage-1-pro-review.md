# QFL-W7 — этап 1: pro-review

База сравнения: `git diff 38207df` (некоммиченные правки, ветка `feature/QFL-W7-push-share-landing`).
Методология: в репо нет проектного скилла `pro-review` — ревью по рубрике A (`CLAUDE.md`) + рубрике B
(senior best-practices). Прогнаны фактические гейты: `flutter analyze` (0 issues), `flutter test
test/core/widgets/load_failure_view_test.dart` (13 passed), backend `ruff check` + `ruff format --check`
+ `mypy` (0 issues) и `pytest tests/test_fantasy_rivals_seed.py` (6 passed) — все на изменённых файлах.

## Сводка по severity
- 🔴 critical: 0
- 🟠 major: 1
- 🟡 minor: 0
- ⚪ nit: 1

## Находки

1. 🟠 major — `mobile/lib/core/widgets/club_logo.dart` (весь файл, не тронут этим этапом) +
   все 9 call site'ов (`match_card.dart:65`, `match_header.dart:114`, `standings_table.dart:127`,
   плюс 6 старых: `team_screen.dart`, `player_screen.dart`, `widgets/team_list.dart`,
   `leagues/widgets/league_card.dart`, `profile/widgets/favorite_club_selector.dart`,
   `fantasy/widgets/player_picker_sheet.dart`) — критерий приёмки «WHEN `club_logos_enabled=false`
   THEN на всех экранах видна монограмма» не покрыт автотестом нигде: `clubLogosEnabledProvider`
   встречается в тестах ровно два раза (`mobile/test/features/catalog/team_screen_test.dart:144,168`)
   и оба раза только со значением `true`; выделенного `club_logo_test.dart` нет вовсе (есть только
   `club_monogram_test.dart`, который тестирует нижестоящий `ClubMonogram`, а не переключение
   `ClubLogo`). Регресс переключателя — например, кто-то уберёт `!ref.watch(clubLogosEnabledProvider)`
   из условия или новый call site снова подставит голый `ClubMonogram` — не упадёт ни в одном
   прогоне `flutter test`, только на ручном devtools-verify/user-review, который не гоняется на
   каждый коммит. Фикс: добавить `club_logo_test.dart` — виджет-тест с `ProviderScope(overrides:
   [clubLogosEnabledProvider.overrideWithValue(false)])`, проверяющий, что рендерится
   `ClubMonogram`, а не `Image.network`, и (по возможности) хотя бы один тест на
   match_card/match_header/standings_table с тем же оверрайдом, раз это как раз предмет долга.

## Проверено и подтверждено чистым

- Гард `_refuse_outside_debug` в `seed_fantasy_rivals.py`: вызывается первой строкой `handle()`,
  до разбора `series_id` и любой записи; обхода флагом нет (соответствует решению kickoff 1);
  сообщение объясняет причину отказа (критерий приёмки выполнен). Негативный тест
  `test_command_refuses_to_run_outside_debug` проверяет не только `CommandError`, но и что до
  записи не дошло (нет `FantasyTeam` соперников, `deadline_at` тура не сдвинут) — сильный тест.
- Автоюз-фикстура `debug_mode` в `backend/tests/test_fantasy_rivals_seed.py:51-59` — по прямому
  запросу проверена отдельно и **дефекта не найдено**: все шесть тестов файла вызывают
  `call_command("seed_fantasy_rivals", …)`, то есть всем нужен `DEBUG=True`, который
  pytest-django иначе форсирует в `False`; фикстура — обычный `settings`-fixture, откатывается
  сама после каждого теста; единственный тест гарда переопределяет `DEBUG=False` явно перед
  вызовом и это единственное, что ему нужно от автоюза (сам факт автоюза здесь избыточен, но не
  вреден). Область действия — только этот файл (он целиком про `seed_fantasy_rivals`), не весь
  тестовый прогон проекта — утечки в другие модули нет.
- `inputDecorationTheme` (`app_theme.dart:141-170`) — все шесть слотов рамки заведены через общую
  `_inputBorder()`, цвета и типографика только из `AppColors`/`AppTypography` (без хардкода),
  фон `surfaceRaised` обоснован в комментарии (совпадает с работой поля и на экране, и в листе).
- `ClubLogo` на трёх экранах недели 3 — подключён по образцу (`logoUrl` прокинут), сам компонент
  переиспользован как есть (kickoff), не переписан заново.
- Имя приложения: все 7 фактических мест (`AndroidManifest.xml:10`, `Info.plist` — `CFBundleDisplayName`
  и `CFBundleName`, `web/index.html` — `apple-mobile-web-app-title` и `<title>`, `web/manifest.json` —
  `name` и `short_name`) приведены к `QFL` единообразно; проверено `grep` по всему `mobile/` — других
  вхождений `qfl`/`Qfl` как имени приложения не осталось (только сама схема ссылки `qfl://`, которая
  и должна быть строчной).
- Кнопка повтора при 429 `throttled`: `waitHelps`/`retryDelayLabel` (`error_labels.dart`) и ветка в
  `LoadFailureView` — активна сразу, без тикающего отсчёta (решение kickoff 2), пауза округляется
  вверх (`retryDelayLabel`, доля секунды → следующая целая секунда/минута). Покрыто тремя новыми
  виджет-тестами (обычная пауза, пауза > минуты, без `Retry-After`) плюс существующим тестом «у
  отказа по правилу нет кнопки» для не-throttled кода — критерий «кроме throttled кнопки по-прежнему
  нет» не регрессировал.
- i18n: `errorRetryAfterSeconds`/`errorRetryAfterMinutes` заведены во всех трёх ARB (kk/ru/en) с
  описаниями и плейсхолдерами — казахский вариант учитывает отсутствие множественного числа после
  числительного, как и остальной реестр.

## Nit

- ⚪ `error_labels.dart:117-121` — `waitHelps` включает `sms_quota_exceeded` в один список с
  `throttled`. Проверено адверсариально: единственный потребитель `waitHelps`/`retryDelayLabel` —
  `LoadFailureView` (`grep -rn waitHelps mobile/lib` — больше нигде), а `sms_quota_exceeded`
  бросается только `backend/apps/accounts/services.py:53` → `codes.py:200` на эндпоинте запроса
  SMS-кода, который показывается через собственный механизм паузы экрана входа
  (`sign_in_controller.dart:194-203`, свой `_pauseAfter`/`_resendPause`), а не через
  `LoadFailureView` — то есть ветка сейчас недостижима с реального экрана, дефекта в проде нет.
  Но если её всё же когда-нибудь заведут через `LoadFailureView`: `SmsQuotaExceededError` — обычный
  `DomainError` (400), не DRF `Throttled`, `Retry-After` для него никогда не выставляется
  (`_retryAfterOf` разбирает только заголовок), а окно квоты — до суток (`codes.py`, `_DAY_SEC =
  86400`); кнопка «повторить сейчас» без единого слова о паузе была бы обманчивой на таком окне.
  Предложение: либо сузить `waitHelps` до `'throttled'` (это единственный код, названный в критерии
  приёмки этапа), либо оставить как задел на будущее, но явно пометить комментарием «недостижимо
  сегодня, зарезервировано под …» и добавить тест, когда появится реальный call site.

## Вердикт

**Approve with comments.** Единственная major-находка — пробел в тестовом покрытии критерия
`club_logos_enabled=false`, который прямо назван в критериях приёмки этапа; сама реализация (гард,
тема, кнопка повтора, имя приложения) корректна и подтверждена прогоном gates. Рекомендация —
закрыть пробел тестом до `user-review`, либо явно принять как долг с owner'ом и сроком.

## Что проверено

Полный диф этапа (`git diff 38207df`, 16 файлов) прочитан целиком (не только хунки); прогнаны
`flutter analyze`, `flutter test test/core/widgets/load_failure_view_test.dart`, backend `ruff
check`/`ruff format --check`/`mypy`/`pytest tests/test_fantasy_rivals_seed.py` на изменённых файлах;
адверсариально перепроверены обе точки, на которые отдельно указал заказчик проверки (тестовое
покрытие `club_logos_enabled` и корректность автоюз-фикстуры `debug_mode`) — код прочитан вплоть до
бэкендовых источников домена (`accounts/codes.py`, `accounts/errors.py`, `config/exceptions.py`,
`sign_in_controller.dart`), а не только диф. Не проверялось: рантайм/визуально (Chrome DevTools) —
вне периметра pro-review, это отдельный шаг пайплайна (`devtools-verify`); дедуп с дизайн-китом
(`ds-parity`) и мёртвый код (`dead-code`) — тоже отдельные чекеры.
