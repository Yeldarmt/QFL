# ds-parity — QFL-W6, этап 4a

Кит: `mobile/lib/core/` (`widgets/`, `theme/`, `football/`, `l10n/`, `time/`, `money/`) —
отдельного репозитория UI-кита в проекте нет (`.claude/pipeline.config.md`: `ui_lib: —`),
поэтому предусловие о свежести внешних рефов не применяется.

Прогон: 2026-09-01, до fix-loop. Отметки **[починено]** проставлены оркестратором после.

## Вывод

Прямых дублей китовых виджетов нет: три спорные пары разобраны и признаны разными по
функции. Найдено пять находок — один буквальный дубль утилиты, один непереиспользованный
приём с видимой пользователю потерей, один драйф типографики, один накопившийся паттерн
и один отход от конвенции локали.

| # | Наше | Аналог в `core/` или соседней фиче | Вердикт | Что сделано |
|---|---|---|---|---|
| 1 | `_Fact` (`team_header.dart`) | `core/widgets/fact_row.dart` | не дубль: другая ось, значение — виджет, а не строка | — |
| 2 | `_Notice` (`squad_field.dart`) | `core/widgets/data_age_banner.dart` | не дубль: `DataAgeBanner` сшит с `leagueTimeProvider` и одним ключом, непараметризуем | — |
| 3 | `_EmptySquad` (`squad_field.dart`) | `core/widgets/status_view.dart` | частичный драйф типографики: `bodySmall.copyWith(onSurfaceVariant)` против `bodySmall` | **[починено]** перекраска снята |
| 4 | `_SectionTitle` + подзаголовок амплуа | `match_lineups._GroupTitle`, `squad_list`, `match_lineups` | 5 локальных реализаций заголовка секции; драйф `labelSmall` против `labelMedium` на одной и той же строке `position.label(l10n)` | **[частично]** размер выровнен по `_GroupTitle`; вынос `SectionTitle` в `core/` — в задел недели |
| 5 | `remainingUntil` (`data/deadline.dart`) | `_ResendButtonState._remaining()` (`sign_in_screen.dart`) | буквальный дубль, построчно, вместе с обоснованием | **[починено]** вынесено в `core/time/countdown.dart`, оба места зовут его |
| 6 | `DeadlineCountdown` | `LiveRefreshTicker` (`matches/data/live_polling.dart`) | не дубль: у одного выход — поток для провайдера, у другого — пиксели. Но с `_ResendButton` это третья реализация жизненного цикла таймера | **[частично]** гейт переднего плана добавлен; `CountdownBuilder` в `core/` — в задел недели |
| 7 | `TeamCreationForm._errorText` | `fieldMessage` (`sign_in_screen.dart`) | **потеря функции**: `fields` не читались, отказ валидатора DRF по длине имени показывался как «что-то пошло не так» | **[починено]** extension поднят в `core/api/api_exception.dart`, форма читает его первым, тест добавлен |
| 8 | `SquadField` | `catalog/widgets/squad_list.dart` | не дубль: ростер против расстановки; общее (`groupByPosition`) уже вынесено и переиспользовано | — |
| 9 | `Localizations.localeOf(context).toString()` | `l10n.localeName` (4 из 4 соседних мест) | отход от конвенции: `localeName` прогнан через `Intl.canonicalizedLocale` | **[починено]** |
| 10 | Литералы `96` / `20` / `48` | `AppSpacing` | приемлемо: 8 прецедентов в репо (`status_view`, `form_badges`, `standings_table`, `round_strip`, `match_card`) — это размеры компонента, а не шаг сетки | — |

## Категории без находок

- **Состояния экрана** — `LoadFailureView`, `StatusView`, `ScrollableStatus`, `AccountGuard`
  скомпонованы, копий нет.
- **Деньги** — `Money.parse(...).format(locale)` из `core/money/`, своего форматирования нет.
- **Ошибки API** — `callApi` + `ApiException` + `error_labels` переиспользованы.
- **Локализация кодов** — `position.label(l10n)` из `core/l10n/enum_labels.dart`.
- **Кеш** — `CacheFirstLoad` осознанно не используется (решение kickoff, обоснование в
  `my_team_repository.dart`). Это мотивированный отказ, а не пропуск кита.
- **Карточка игрока в `Wrap`** — аналогов в репо нет вовсе; изобретения велосипеда нет.

## Осознанно остаётся локальным

`SquadSlot`, `_PositionRow`, `_BenchRow`, `_Armband` — завязаны на `SquadPlayer` и ARB-ключи
фэнтези. Пересмотреть на 4b, когда те же карточки понадобятся рынку трансферов.
`CountdownScale`, `scaleFor`, `countdownLabel` — правило показа с ключами `fantasyCountdown*`.
`SquadLayout` — доменная структура, не вёрстка.

## Задел на конец недели (финальный ds-parity перед PR)

- **`CountdownBuilder` → `core/time/`**: `Timer.periodic` + `AppLifecycleListener` +
  `didUpdateWidget` + `clockProvider` + однократный `onExpired`, наружу `builder(context,
  remaining)`. Забирает три реализации и попутно чинит `_ResendButton`, которому не хватает
  пересчёта при возврате из фона.
- **`SectionTitle` → `core/widgets/`**: `title` + `trailing` + `isSubtitle`, сведённые
  паддинги. Пять call-site в трёх фичах.
- **`LetterBadge`** — слабый кандидат: идиома `Semantics(полное слово) → цветной контейнер →
  `ExcludeSemantics(буква)` встречается трижды, но три случая расходятся во всём визуально.
  Скорее правило в CLAUDE.md, чем виджет.
- **`AppIconSize`** — репозиторий непоследователен: размер иконки местами из `AppSpacing`,
  местами числом. Не регрессия 4a.
