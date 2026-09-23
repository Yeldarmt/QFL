# pro-review — QFL-W11, этап 3 «Дом фэнтези»

Дата: 2026-09-24
Область: `81f9ed9` → рабочее дерево (этап не закоммичен на момент прогона).
Стек: mobile-only (backend в этом этапе не трогали — подтверждено `git diff --stat 81f9ed9`).

Проверено целиком: `mobile/lib/features/fantasy/home_screen.dart` (новый),
`mobile/lib/features/fantasy/round_summary_providers.dart` (новый),
`mobile/lib/features/fantasy/data/round_summary_repository.dart` (новый),
`mobile/test/features/fantasy/home_screen_test.dart` (новый),
`mobile/lib/core/router/app_router.dart`, `mobile/lib/core/router/app_routes.dart`,
`mobile/lib/features/fantasy/fantasy_screen.dart`,
`mobile/lib/l10n/arb/app_{kk,ru,en}.arb`, `.claude/tasks/QFL-W11/STAGES.md` (этап 3).

Для сверки дедупа и конвенций дополнительно прочитаны целиком: `data/round_choice.dart`,
`round_points_providers.dart` + `data/round_points_repository.dart` (образец репозитория),
`widgets/header_fact.dart`, `widgets/transfers_header.dart`, `widgets/team_header.dart`,
`widgets/round_total_card.dart`, `widgets/deadline_countdown.dart`, `core/auth/account_guard.dart`,
`my_team_providers.dart` (фрагменты), `points_screen.dart` (фрагменты), `api/models/round_summary.dart`.

Прогнано локально: `flutter analyze` (весь `mobile/` — 0 issues, совпадает с baseline),
`flutter test test/features/fantasy/home_screen_test.dart` — 9/9 passed, подтверждает заявленное
в STAGES.md.

## Вердикт: Request changes

Сводка по severity: 🔴 0 · 🟠 1 · 🟡 1 · ⚪ 0

## Находки

- 🟠 Major — `mobile/lib/features/fantasy/home_screen.dart:121` — `DeadlineCountdown` дома не
  получает `onExpired`, в отличие от двух других мест использования того же виджета.
  Проблема: `team_header.dart:149` и `transfers_header.dart:81` оба передают
  `onExpired: onDeadlinePassed`, который переводит экран в режим чтения (`_isLocked = true`)
  live, пока дедлайн проходит на глазах у открытого экрана — так критерий «кнопки правки
  состава неактивны» держится и во время самого перехода, не только при следующей загрузке.
  На доме `DeadlineCountdown(deadline: round.deadlineAt)` без колбэка: `_Team` —
  `StatelessWidget`, доступа к `ref` нет, и включённость кнопок `Pick Team`/`Трансферы`
  считана один раз из `myTeamProvider` (не `autoDispose`, без поллинга — см. `my_team_providers.dart:114`).
  Сценарий: человек открывает дом за несколько секунд до дедлайна открытого тура → строка
  «Дедлайнға дейін» сама у себя переключается на «заблокировано» (внутреннее состояние
  `DeadlineCountdown`), но `FilledButton`/`OutlinedButton` («Pick Team», «Трансферы») остаются
  кликабельными до следующей ручной перезагрузки `myTeamProvider`, хотя сервер уже не примет
  правку — расхождение с тем же виджетом на «Моей команде» и на трансферах.
  Фикс: превратить `_Team` в `ConsumerWidget`/`ConsumerStatefulWidget` (или поднять колбэк из
  `_Home`, у которого уже есть `ref`) и передать `onExpired: () => ref.invalidate(myTeamProvider)`
  (или локальный флаг наподобие `_isLocked`, как в `fantasy_screen.dart`/`transfers_screen.dart`)
  в `DeadlineCountdown` на строке 121.

- 🟡 Minor — `mobile/lib/features/fantasy/home_screen.dart:219-224` — переиспользованы чужие по
  смыслу строки `fantasyNoRoundTitle`/`fantasyNoRoundBody` для другого состояния.
  Проблема: в ARB эти ключи документированы как «У серии не осталось туров, принимающих
  правки: `MyTeam.round` пуст» (`app_kk.arb:798-803`) — то есть «нет ОТКРЫТОГО тура». На доме
  они показаны в `_LastRound._rounds`, когда `roundToShow(rounds, now)` вернул `null`, а это
  происходит только при `rounds.isEmpty` — «в серии НЕТ туров вообще» (не про открытость).
  Практически недостижимо при нормальных данных (серия всегда приезжает со списком туров
  сезона), поэтому не поднимаю до Major, но копия не подходит по смыслу тому состоянию, в
  котором её показывают: «Ашық тур жоқ / Келесі тур ашылғанда құрамды өзгертуге болады» звучит
  как обещание будущего тура, хотя блок стоит НЕ рядом с кнопками правки состава, а в блоке
  сводки прошедшего тура.
  Фикс: либо завести отдельные ключи под «в серии нет туров» (если состояние вообще достижимо
  и стоит объяснять отдельно), либо явно задокументировать в коде, что ветка защитная и
  переиспользование сознательное.

## Что подтверждено адверсариально (без находок)

- Критерии приёмки этапа (STAGES.md §«Этап 3») сверены построчно с кодом и тестами:
  тройка «среднее — мои очки → — максимум →» за `roundToShow` (тот же выбор, что на
  `points_screen.dart:106,128`, никакого расхождения туров дом/расшифровка); отсутствие
  команды ведёт на приглашение, не нули (`_NoTeam`, тест «без команды дом зовёт её завести»);
  неподведённый тур — текст `pointsNotCountedYet`, не ноль; кнопка трансферов
  `push` + `BackButton` возвращает на дом (тест подтверждён живым прогоном); гость видит
  `AccountGuard`, иконка входа в дом скрыта по `sessionProvider`; офлайн — `LoadFailureView`
  (`Байланыс жоқ`), не пустая тройка.
  Единственное отклонение — Major выше (живая деактивация кнопок при дедлайне, открытом
  прямо на доме).
- Гейт 1 (корень таба) закрыт по решению kickoff — дом на `/fantasy/home`, вход иконкой из
  шапки «Моей команды» (`fantasy_screen.dart`); решение записано и не является находкой.
- Дедуп/кросс-этапная сверка: `HeaderFact`, `SectionTitle`, `StatusView`, `LoadFailureView`,
  `AccountGuard`, `DeadlineCountdown`, `TeamEmblem`, `roundToShow` переиспользованы без своих
  копий. `RoundSummaryRepository`/`roundSummaryProvider` — новый тонкий слой поверх контракта
  этапа 2, структура 1-в-1 с образцом `round_points_providers.dart`/`round_points_repository.dart`
  (репозиторий без кеша с тем же обоснованием по `live`/`provisional`, семейство
  `AsyncNotifierProvider.family` с `noAutomaticRetry`, наблюдение `sessionProvider` внутри
  `build()` по той же причине про keep-alive-семейства). Дублей с `transfers_screen.dart`,
  `transfers_header.dart`, `header_fact.dart`, `squad_view_switch.dart`,
  `transfer_confirm_sheet.dart`, `data/transfer_diff.dart` не найдено — новый код не повторяет
  ни один из них. Повтор паттерна `Row(children: Expanded(HeaderFact))` в `_Summary` и в
  `TransfersHeader`/`TeamHeader` есть, но сама переиспользуемая единица (`HeaderFact`) уже
  общая — обёртка `Row` из трёх строк не тянет на отдельный Major.
  Новый роут `/fantasy/points/:team` — подроут существующего `PointsScreen(team: ...)`,
  параметр `team` там уже был предусмотрен этапом 2 (комментарий в `points_screen.dart` про
  лиги), второго экрана не заведено.
- §11: бизнес-логики во виджетах нет — `roundToShow` (чистая функция) вызывается так же, как в
  `points_screen.dart`, разбор ответа — в репозитории/провайдере. Цвета/отступы — только
  `Theme.of(context)`/`AppSpacing`/`AppRadius`, хардкода не найдено. Пользовательских строк вне
  ARB нет — все девять новых ключей есть во всех трёх локалях (`fantasyHomeTitle` и далее),
  проверено скриптом по трём ARB-файлам.
- `flutter analyze` (весь mobile) — 0 issues, совпадает с baseline пайплайна; тест-файл
  прогнан локально — 9/9 passed.

## Что не проверено (вне области этого прогона)

- Живое сравнение вариантов корня таба на эмуляторе (гейт 1) — предмет отдельного user-review
  этого же этапа, не статического ревью.
- devtools-verify/figma-compare — skip по конфигу (design_source: none, мобильный контекст).
- i18n-sweep как отдельный прогон — не входит в pro-review, у этапа он в пайплайне обязателен
  отдельным шагом.
