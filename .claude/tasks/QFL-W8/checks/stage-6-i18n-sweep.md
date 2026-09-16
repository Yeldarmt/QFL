# i18n-sweep — QFL-W8, этап 6 «Карточка игрока в шите выбора»

База сравнения: `git diff 219c294` + untracked `mobile/lib/features/fantasy/widgets/form_sparkline.dart`, `mobile/test/support/picker.dart`.

Механизм (по `.claude/pipeline.config.md`, поле `i18n`): mobile — ARB (`mobile/lib/l10n/`), три локали kk/ru/en, **kk — шаблон** (`gen-l10n` фолбэк на недостающий ключ подставляет казахский). Enum-подписи — исчерпывающий `switch` по сгенерированным `*Enum` в `lib/core/l10n/enum_labels.dart`.

## Находки

Хардкода пользовательского текста, склейки, ручной плюрализации, форматирования без локали и динамических ключей в дифе **не обнаружено**. Таблица ниже пустая по существу — фиксирую это явно, а не молчанием.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | находок нет | — | — | — |

## Что проверял прицельно (по заданию)

1. **Подписи готовности и источника — по enum, не по значению.**
   `mobile/lib/core/l10n/enum_labels.dart:117-142` — `AvailabilityStatusLabel.label()` и `AvailabilityOriginLabel.label()` оба исчерпывающие `switch` по `AvailabilityStatusEnum`/`AvailabilityOriginEnum` с веткой `$unknown => l10n.unknownCode`. Ключ ARB не собирается из значения (не `'availabilityStatus$value'`). ОК, соответствует паттерну остальных enum-подписей в этом же файле (`MatchStatusLabel`, `PlayerPositionLabel` и т.д.).

2. **Форматирование чисел через `intl` с локалью.**
   - `mobile/lib/core/football/points_format.dart:21-26` — `averagePoints()` → `NumberFormat.decimalPatternDigits(locale: locale, decimalDigits: 1)`. Локаль — явный параметр функции, не жёстко зашита.
   - `mobile/lib/features/fantasy/widgets/player_picker_sheet.dart` (`_ownershipShare`, рядом с `_Metrics`) → `NumberFormat.decimalPercentPattern(locale: locale, decimalDigits: 1)`, локаль берётся из `l10n.localeName` в `_Metrics.build`. Комментарий в коде прямо объясняет, почему не склейка (разделитель дробной части и пробел перед `%` зависят от языка).
   Обе точки — обёртки над `intl` с явной локалью, склейки строки со знаком/разделителем нет. Формат без локали не найден.

3. **Два исключения в `arb_completeness_test.dart` (`fantasyPickFormLabel`, `availabilityStatusSuspended`).**
   Тест сравнивает ru/en против kk-шаблона и требует несовпадения (иначе строка «скопирована, не переведена»). Для этих двух ключей ru буквально совпадает с kk: `"Форма"` / `"Форма"`, `"Дисквалификация"` / `"Дисквалификация"`. Комментарий в тесте (`mobile/test/core/l10n/arb_completeness_test.dart`, рядом с добавленными исключениями) объясняет это футбольными заимствованиями, которые казахскоязычная спортивная пресса и КФФ пишут так же, как русская, — не переводом «в лоб» описательными словами (`«ойын пішіні»`).
   Оценка: заимствование правдоподобно (оба термина — общий постсоветский спортивный жаргон, в казахской спортивной лексике действительно нередко остаются нетранслитерированными), паттерн исключения такой же, как у более ранних принятых исключений в этом же тесте (`matchMinute`, `formLetterWin/Draw/Loss`, `matchScore` и т.д. — все с обоснованием в комментарии). En-версии при этом отличаются (`Form`, `Suspended`), то есть исключение не маскирует реальный пропуск перевода en. Технически оправдано; единственная невозможная-для-статического-чекера проверка — носитель казахского должен подтвердить термин на UI-ревью, но блокировать не считаю нужным.

4. **Русские `description` перечислений в OpenAPI/схеме — не попадают в UI.**
   `backend/apps/fantasy/availability.py` (`Origin(models.TextChoices)`), `backend/apps/fantasy/serializers.py` (`AvailabilitySerializer.status/origin` → `ChoiceField`), `backend/config/schema.py` (`AVAILABILITY_STATUS`/`AVAILABILITY_ORIGIN`), `docs/openapi.yaml` (`AvailabilityStatusEnum`/`AvailabilityOriginEnum` с `description: |- * 'fit' - Готов...`).
   Проверил сгенерированные `mobile/lib/api/models/availability_status_enum.dart` и `availability_origin_enum.dart`: русские подписи попадают ТОЛЬКО в doc-комментарий над `enum` (`/// * 'fit' - Готов.`) — это артефакт генератора клиента для разработчика, не строка кода. Рантайм-значение — `json` (`'fit'`, `'manual'` и т.д.), `toString()` возвращает `json`, а не русский label. Пользовательскую подпись строит `enum_labels.dart` через ARB (см. п.1). Утечки русской копии в интерфейс нет.

## Полнота локалей

23 новых ключа (`fantasySortPointsDesc/Asc`, `fantasySortFormDesc/Asc`, `fantasySortOwnershipDesc/Asc`, `fantasyPickPointsLabel`, `fantasyPickFormLabel`, `fantasyPickOwnershipLabel`, `fantasyPickAvailabilityLabel`, `availabilityStatusFit/Doubtful/Injured/Suspended`, `availabilityOriginManual/Derived/Source`, `fantasyPickMissesRound`, `fantasyPickInjuriesUnknown`, `fantasyPickExpand/Collapse`, `fantasyPickFormChart`, `fantasyPickNoStats`) присутствуют во всех трёх файлах (`app_kk.arb`, `app_ru.arb`, `app_en.arb`) с одинаковым набором ключей и описанием у каждого в kk-шаблоне.

- kk: +23 ключа (шаблон, полный набор)
- ru: +23 ключа (полный набор; 2 намеренных совпадения с kk — см. выше)
- en: +23 ключа (полный набор, независимые переводы)

Расхождений в составе ключей между языками нет; неиспользуемых новых ключей (добавлен, но нигде не вызывается) — не найдено, все 23 использованы в `enum_labels.dart` / `player_picker_sheet.dart`.

## Осознанно не переводится

- `fantasyPickFormLabel` (ru = kk, `"Форма"`) и `availabilityStatusSuspended` (ru = kk, `"Дисквалификация"`) — заимствования футбольной терминологии, задокументированы как исключение в `arb_completeness_test.dart` с обоснованием (казахская спортивная пресса/КФФ используют те же слова, что и русская). En отличается, так что это не маскировка пропущенного перевода.
- Русский `description` у `TextChoices`/enum в OpenAPI-схеме (`Origin`, `PlayerAvailability.Status`) — документация контракта для разработчиков (Swagger/схема, doc-комментарий сгенерированного Dart), не пользовательская копия; подтверждено трассировкой до сгенерированных enum-файлов.
- Заметка администратора (`availability.note`) сознательно не выводится в UI (см. комментарий в `_PlayerCard`, `player_picker_sheet.dart`) — она одноязычна и в казахском интерфейсе показывалась бы на языке ввода; это решение kickoff этапа 6, не хардкод и не пропуск перевода.
