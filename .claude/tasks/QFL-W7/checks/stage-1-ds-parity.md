# DS parity — QFL-W7, этап 1 (долги недели 6)

База сравнения: `git diff 38207df` (правки не закоммичены, ветка `feature/QFL-W7-push-share-landing`).
Контекст: `mobile/` (Flutter/Dart). Кит проекта — `mobile/lib/core/` (`ui_lib: —` в `pipeline.config.md`):
`core/widgets/`, `core/theme/`, `core/l10n/`, `core/football/`, `core/time/`, `core/money/`.
Material-компоненты Flutter заменять не требуется, периметр — `features/` ↔ `core/`.

Этап не заводит новых локальных компонентов, а закрывает три долга W6 (см.
`QFL-W6/checks/final-ds-parity.md`, находки №3 и «требует живого прогона: `inputDecorationTheme`»,
плюс `throttled` без кнопки повтора из STAGES.md этапа 1). Прогон: диф + три параллельных
breadth-свипа субагентами по всему `mobile/lib/features/` (и `core/` заодно) — по одному на каждую
ось долга.

## Итог прогона

Диф закрывает все три долга полностью — по всем трём осям breadth-свип **не нашёл** ни одного
оставшегося обхода кита в `features/`.

| # | Ось | Наше (было) | Кит | Остаток в `features/` | Вердикт |
|---|-----|-------------|-----|------------------------|---------|
| 1 | Логотип клуба | голая `ClubMonogram` в 3 файлах | `core/widgets/club_logo.dart` (рубильник §5.2 + фолбэки) | **0** — `grep ClubMonogram` по `features/` пуст, все 10 `logoUrl:`-вызовов идут через `ClubLogo` | закрыто полностью |
| 2 | Оформление поля ввода | 5 `TextField` на стоковых умолчаниях Material | `inputDecorationTheme` в `app_theme.dart` | **0** — в `features/` и `core/` всего 5 `TextField`/`TextFormField`, все пять — уже починенные, ни один не задаёт свой `fillColor`/`border`/`contentPadding` | закрыто полностью |
| 3 | Решение «предлагать ли повтор» | `throttled` (429) шёл как понятый отказ без кнопки | `error_labels.dart` (`waitHelps`, `retryDelayLabel`) + `load_failure_view.dart` | **0** новых обходов; см. ниже про `sign_in` — старый, осознанно отдельный случай | закрыто, кроме заранее принятого исключения |

## Детали по осям

### 1. `ClubLogo`

`grep -rn "ClubMonogram" lib/features/` — пусто. Единственные ссылки на `ClubMonogram` вне своего
файла — внутренний фолбэк `club_logo.dart` (так и задумано) и тесты
(`test/core/widgets/club_monogram_test.dart`, `test/features/catalog/team_screen_test.dart:147,162` —
проверяют именно фолбэк `ClubLogo`, а не обход). Хендролл-варианта (`Container`/`CircleAvatar` с
буквой, голый `Image.network`) нигде не осталось: единственный `Image.network` в `lib/` — внутри
самого `club_logo.dart`. Все 10 мест с `logoUrl:` в `features/` (`standings_table.dart`,
`team_screen.dart`, `player_screen.dart`, `team_list.dart`, `league_card.dart`, `match_header.dart`,
`match_card.dart`, `favorite_club_selector.dart` ×2, `player_picker_sheet.dart`) идут через `ClubLogo`.

Модели `Team`/`TeamShort` объявляют `logoUrl` **обязательным** полем — той же строгости, что `name`.
Там, где уже читались `name`/`primaryColor`, `logoUrl` есть без дополнительной прокладки — миграция
нигде не требовала протаскивать недостающее поле.

### 2. `inputDecorationTheme`

Во всём `mobile/lib/features/` и `mobile/lib/core/` существует ровно пять `TextField`
(`TextFormField` не встречается вовсе) — те самые пять полей из формулировки долга (вход по
телефону ×2, вступление в лигу, создание лиги, название команды). Все пять описывают
`InputDecoration` только контентом (`labelText`/`hintText`/`helperText`/`errorText`), без
`fillColor`, `filled`, ручных `border*`, `contentPadding` или раскрашенных `labelStyle`/`hintStyle` —
то есть корректно наследуют `Theme.of(context).inputDecorationTheme`. Ложные срабатывания грепа
(`contentPadding` на `ListTile` в `team_list.dart`/`profile_screen.dart`/`favorite_club_selector.dart`,
`labelStyle` на `Chip` в `core/widgets/fact_row.dart`) проверены и не относятся к полям ввода.

### 3. Решение «предлагать ли повтор»

Все "загрузочные" отказы (`AsyncError` в `switch`) во всех экранах-списках/карточках
(`standings_screen`, `catalog/team_screen`, `catalog/player_screen`, `leagues_screen`,
`league_screen`, `matches/match_screen`, `matches_screen`, `fantasy_screen`, `points_screen`,
`player_picker_sheet`) заводятся в `LoadFailureView(onRetry: ...)` — своей классификации кодов
нигде не заведено.

Формы (`join_league_screen`, `league_creation_sheet`, `team_creation_form`) и точечные действия
через `SnackBar` (`fantasy_screen` — сохранение состава, `favorite_club_selector`, `chips_sheet`)
показывают ошибку через `apiErrorLabel`/`formFieldError` — те тоже живут в `error_labels.dart`,
своей копии текста или своего "повторяемо/нет" не заводят. Ни один из них не зовёт
`waitHelps`/`retryDelayLabel` — но это не регресс этапа: у формы и так есть активная кнопка
отправки, отдельного "предложить повтор" решения там никогда не было, и до этого этапа тоже не
было. Не флагаю как находку.

**Единственное частичное исключение — `auth/sign_in_controller.dart`.** Экран входа считает свою
паузу до повторной отправки кода (`_pauseAfter`, `resendAvailableAt`) независимо от
`waitHelps`/`retryDelayLabel`, читая тот же `error.retryAfter` и код `sms_quota_exceeded` напрямую,
и показывает свой отсчёт (`_ResendButton`/`signInResendIn`). Это **не новый обход** и не пропуск
этапа — сам `error_labels.dart` называет его осознанным исключением дословно: *«Дело не в экране
входа, где у повтора своя пауза»* (докстрока `waitHelps`, добавленная этим же дифом). Причина
разделения по существу: у входа это проактивная кнопка "выслать ещё раз" с обратным отсчётом
*до* следующей попытки, а не реактивный экран отказа *после* неудачной загрузки — разная
механика, а не разное оформление одной и той же. Не переносить сейчас; если появится третий
call-site с такой же арифметикой "пауза из `Retry-After` → секунды/минуты", тогда есть о чём
консолидировать.

## Кандидаты в кит

Все три добавления этапа уже лежат в ките, и не в `features/` — самого вопроса "не пора ли
вынести" для них нет:

- `inputDecorationTheme` — тема, единая точка, применяется автоматически. Правильное место, ничего
  выносить не с чего.
- `ApiDomainErrorLabel.waitHelps` / `.retryDelayLabel` — расширение на `core/l10n/error_labels.dart`,
  используется централизованно из `LoadFailureView`. Правильное место.
- Ветка `waitHelps` в `LoadFailureView` — там же, где и вся остальная классификация отказов.

Единственный пограничный кандидат — не из дифа этапа, а рядом с ним: `retryDelayLabel`
(секунды/минуты, округление вверх) и `_ResendButton`/`signInResendIn` в `sign_in_controller.dart`
считают одну и ту же величину (`Retry-After` → человекочитаемая пауза) двумя разными путями.
Сейчас это два call-site'а на разную механику (см. выше) — по правилу «трёх» проекта
(зафиксировано в `QFL-W6/checks/final-ds-parity.md` про `SingleFieldForm`) рано заводить общую
функцию форматирования паузы. Не заводить долг отдельно — это тот же класс, что уже сознательно
закрыт в W6 (`AsyncView`/`SheetHeader`/`SingleFieldForm` — «выносы в кит: нет», STAGES.md
QFL-W7 этап 1, решение kickoff).

## Осознанно локальное

- Пауза повторной отправки кода на экране входа (`sign_in_controller.dart`) — своя механика
  (проактивный резенд с обратным отсчётом), не дубль `LoadFailureView`; исключение названо прямо в
  докстроке `waitHelps`.
- `apiErrorLabel`/`formFieldError`-потребители без вызова `retryDelayLabel` (формы и `SnackBar`
  точечных действий) — у них нет и не было отдельного "предлагать повтор" решения, добавлять его
  не входит в долг этапа.

## Не проверялось

`backend/`, `landing/`, `mobile/l10n/` на полноту (это `i18n-sweep`), рантайм (`devtools-verify` —
следующий чекер этапа), `flutter analyze`/`flutter test` не запускались — прогон только читал код.
Смена имени приложения и гард `DEBUG` у `seed_fantasy_rivals` — вне периметра ds-parity, там нет
дизайн-системной стороны.
