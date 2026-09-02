# i18n-sweep — QFL-W6, этап 6 «Экран очков с расшифровкой по игроку»

База сравнения: `git diff a3fe9ca` + untracked-файлы (`git status`).
Механизм: Flutter ARB, `mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb`, шаблон — kk (по конфигу `i18n` в `pipeline.config.md`), классы генерируются `make gen-l10n`, в git не коммитятся.

## Результат

Находок нет. Ни один класс (хардкод / неполная локаль / динамический ключ / формат без локали / склейка / плюрализация) не сработал.

## Что смотрел

**Код экрана и виджетов** (все новые/изменённые файлы этапа):
`mobile/lib/features/fantasy/points_screen.dart`, `widgets/player_points_tile.dart`, `widgets/round_summary.dart`, `data/round_breakdown.dart`, `data/round_choice.dart`, `round_points_providers.dart`, `data/round_points_repository.dart`, `core/widgets/armband.dart`, `core/widgets/round_strip.dart` (переезд из `features/matches/widgets/`), правки `fantasy_screen.dart`, `widgets/chips_sheet.dart`, `widgets/squad_field.dart`, `matches_screen.dart`, `core/router/app_router.dart`, `core/router/app_routes.dart`.

Весь пользовательский текст идёт через `AppL10n.of(context)` / ARB-ключи. Хардкода не найдено.

**Машинные коды → подпись (явный `switch`, не склейка ключа):**
- `mobile/lib/core/l10n/rule_labels.dart` — `ruleCodeLabel(code, l10n)`, явный `switch` по строке `rule_code`, 14 веток (13 кодов из `RuleCode` бэкенда + `manual_adjustment`). Сверено с backend: `backend/apps/fantasy/rules.py:65-77` перечисляет ровно те же 13 `RuleCode` (APPEARANCE, PLAYED_60, GOAL, ASSIST, CLEAN_SHEET, GOALS_CONCEDED, SAVES, PENALTY_SAVED, PENALTY_MISSED, YELLOW_CARD, SECOND_YELLOW, RED_CARD, OWN_GOAL) — расхождений нет. Незнакомый код не пропадает: фолбэк `l10n.unknownCode` (ключ существовал до этапа, переиспользован верно).
- `mobile/lib/core/l10n/enum_labels.dart` — новые ветки `ChipLabel.label` и `FantasyRoundStatusLabel.label/body`, тоже явный `switch` по значению enum (сгенерированному из OpenAPI), с `$unknown => l10n.unknownCode` — тот же паттерн, что у остальных enum-лейблов в файле. Ни один ключ локали не собирается из `code`/`name` — конвенция репо (комментарии в обоих файлах прямо это фиксируют) соблюдена.

**Форматирование чисел:**
- `mobile/lib/core/football/points_format.dart` — `signedPoints`/`plainPoints` через `NumberFormat`, локаль — обязательный параметр, не глобальная. Все вызовы (`player_points_tile.dart:63,135`, `round_summary.dart:59,67,72,79,84,88`) передают `l10n.localeName`, как и `core/money/money.dart:93-95` (`Money.format`). Единообразно, без падения в английский по умолчанию.

**Словари (38 ключей, добавленных этапом — фактически насчитал 37 уникальных top-level ключей per-locale, различие в счёте несущественно):**
- Состав ключей идентичен во всех трёх ARB (`app_kk.arb`, `app_ru.arb`, `app_en.arb`) — пустой diff множеств ключей, неполных локалей нет.
- У каждого нового ключа есть `@key.description`.
- Осиротевших ключей (есть в словаре, нигде не используется) не найдено — новые ключи по одному разу используются в `rule_labels.dart` / `points_screen.dart` / `player_points_tile.dart` / `round_summary.dart` / `enum_labels.dart`.

**Тест полноты локалей** (`mobile/test/core/l10n/arb_completeness_test.dart`) — этап добавил 4 ключа в список законных заимствований: `ruleGoal`, `rulePlayed60`, `pointsCaptainBonus`, `pointsChipPlayed`.
Проверил по факту (kk vs ru vs en для всех 37 новых ключей): совпадение kk↔ru есть ровно у этих четырёх и ни у одного другого:
- `ruleGoal`: kk/ru = «Гол», en = «Goal» — общефутбольное заимствование, тот же приём уже применялся в `eventGoal` (существующее исключение для ru).
- `rulePlayed60`: kk/ru = «60+ минут», en = «60+ minutes» — «минут» уже используется как принятое заимствование в казахской локали интерфейса (согласуется с `fantasyCountdownMinutes`, тоже в списке исключений).
- `pointsCaptainBonus`: kk/ru = «Капитан ×{multiplier}», en = «Captain ×{multiplier}» — «капитан» уже отдельно заимствовано в `fantasyCaptain` (существующий ключ, kk = «Капитан», тоже числится в исключениях для ru).
- `pointsChipPlayed`: kk/ru = «Фишка: {chip}», en = «Chip: {chip}» — «фишка» уже используется в существующем (доэтапном) ключе `fantasyChipPlayedToast` (kk = «Фишка қосылды»), то есть это не новое решение о заимствовании, а следование уже принятому.
Все четыре — обоснованные заимствования, согласованные с прецедентами, а не копипаста по лени. Комментарии в тесте это же и объясняют.

## Осознанно не переводится

- `manual_adjustment` — не код правила начисления (`ScoringRules` его не содержит), в свитче `rule_labels.dart` отдельная ветка с явным комментарием почему — не находка.
- Пустая строка `body` для `ChipEnum.$unknown` в `chips_sheet.dart` — не пользовательская копия, а плейсхолдер отсутствия описания; поведение не менялось этим этапом (было и раньше в другой форме).
- `l10n.unknownCode` как единая подпись и для кодов правил, и для enum — переиспользование существующего ключа, не дубликат.

## Сводка по языкам

kk (шаблон): +37 ключей · ru: +37 (все переведены, 4 — заимствования, согласованные с прецедентом) · en: +37 (все переведены). Расхождений между локалями нет.

## Класс находок

Пусто по всем шести классам: хардкод — 0, неполная локаль — 0, динамический ключ — 0, формат без локали — 0, склейка — 0, плюрализация — 0.
