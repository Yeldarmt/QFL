# i18n-sweep — QFL-W8, ФИНАЛЬНЫЙ прогон по всей ветке

База сравнения: `git diff d6d44cf...HEAD` (9 коммитов, `c6ed2bf`…`d255310`), ветка
`feature/QFL-W8-player-data`.

Механизм (по `.claude/pipeline.config.md`, поле `i18n`): mobile — ARB
`mobile/lib/l10n/arb/app_{kk,ru,en}.arb`, три локали, **kk — шаблон**
(`mobile/l10n.yaml`: `template-arb-file: app_kk.arb`; недостающий в локали ключ
падает сборкой, не откатывается тихо). Enum-подписи — исчерпывающий `switch` по
сгенерированным `*Enum` в `mobile/lib/core/l10n/enum_labels.dart`, ключ никогда не
собирается из значения. Backend — явные поля `name_kk/name_ru/name_en`, НЕ
modeltranslation (в этой задаче полей с таким паттерном не добавлялось — задача
работает с `TextChoices`/`ChoiceField`, не со справочными именами).

Это повторный проход по уже проверенным этапам 6 и 7 (`checks/stage-6-i18n-sweep.md`,
`checks/stage-7-i18n-sweep.md`) плюс всё, что случилось ПОСЛЕ этих чекеров — в частности,
решение заказчика от 2026-09-17 (см. коммент в коде, `player_picker_sheet.dart:574-579`)
убрать текстовые подписи показателей и тумблер плотности строки, заменив их
иконка+значение с `Semantics`.

## Находки

Хардкода пользовательского текста, неполных локалей, динамических ключей, склейки,
ручной плюрализации и форматирования без локали в дифе всей ветки **не обнаружено**.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | находок нет | — | — | — |

## Что проверял прицельно (по заданию)

1. **Полнота трёх локалей и осиротевшие ключи после удаления тумблера плотности.**
   Сравнил ключи всех трёх ARB программно (`app_kk.arb`/`app_ru.arb`/`app_en.arb`):
   ровно 389 ключей в каждом файле, множества совпадают полностью (симметрическая
   разность пустая в обе стороны). Ключ `fantasyPickDensityToggle`, присутствовавший
   на этапе 7 (`checks/stage-7-i18n-sweep.md`, `checks/stage-7-dead-code.md`), в HEAD
   отсутствует во всех трёх ARB, в сгенерированных `app_l10n_*.dart`, в
   `player_picker_sheet.dart`, в `integration_test/`, в `mobile/test/` — проверено
   `grep -rn "DensityToggle|densityToggle"` по всему `mobile/`, совпадений нет.
   Вместе с ключом ушёл весь механизм: `enum PriceRowDensity`, поле `_density`,
   `_CompactMetric` — тоже не встречаются нигде в дереве. Это не пропуск чистки, а
   согласованное удаление: подписи показателей (`fantasyPickPointsLabel` и т.д.)
   заменены на иконка+значение, а сама подпись сохранена для скринридера через
   `Semantics(label:, value:, excludeSemantics: true)` в новом `_Metric`
   (`player_picker_sheet.dart:632-665`) — три исходных ключа `fantasyPickPointsLabel`,
   `fantasyPickFormLabel`, `fantasyPickOwnershipLabel` остались нужны и используются
   ровно там же, где до правки, просто как `Semantics.label`, а не видимый `Text`.
   Осиротевших ключей нет: все 23 ключа этапа 6 (`fantasySortPointsDesc/Asc`,
   `fantasySortFormDesc/Asc`, `fantasySortOwnershipDesc/Asc`, `fantasyPickPointsLabel`,
   `fantasyPickFormLabel`, `fantasyPickOwnershipLabel`, `fantasyPickAvailabilityLabel`,
   `availabilityStatusFit/Doubtful/Injured/Suspended`,
   `availabilityOriginManual/Derived/Source`, `fantasyPickMissesRound`,
   `fantasyPickInjuriesUnknown`, `fantasyPickExpand/Collapse`, `fantasyPickFormChart`,
   `fantasyPickNoStats`) проверены `grep`-ом по `mobile/lib`, `mobile/test`,
   `mobile/integration_test` — каждый имеет минимум один вызов в коде вне
   сгенерированного `app_l10n_*.dart`.

2. **Русские подписи `choices` из OpenAPI не доезжают до интерфейса.**
   `backend/apps/fantasy/availability.py` (`class Origin(models.TextChoices)`:
   `MANUAL = "manual", "Отметка администратора"` и аналоги),
   `backend/config/schema.py` (`AVAILABILITY_STATUS`/`AVAILABILITY_ORIGIN`),
   `docs/openapi.yaml` — `AvailabilityStatusEnum`/`AvailabilityOriginEnum` несут
   `description: |- * \`fit\` - Готов.` и т.д. Прочитал сгенерированные
   `mobile/lib/api/models/availability_status_enum.dart` и
   `availability_origin_enum.dart` целиком: русский текст лежит ТОЛЬКО в doc-комментарии
   `///` над `enum`; `toJson()`/`toString()` оперируют исходным кодом (`'fit'`,
   `'suspended'` и т.п.), `$unknown` фолбэк тоже не несёт русского текста. Ту же
   проверку сделал по остальным сгенерированным моделям, задетым дифом
   (`player_price.dart`, `sort.dart`, `fantasy_series.dart`, `v1_client.dart`) — все
   новые русские фрагменты там тоже исключительно в `///`-комментариях над полями/методами
   (копия `description`/docstring из OpenAPI), рантайм-логика полей не касается.
   Подпись на экране строит `enum_labels.dart` через `AvailabilityStatusLabel.label()` /
   `AvailabilityOriginLabel.label()` — исчерпывающий `switch` по ARB-ключам
   (`enum_labels.dart:127-155`). Утечки нет.

3. **Форматирование чисел и дат без локали.**
   - `mobile/lib/core/football/points_format.dart` — `plainPoints`/`averagePoints`/
     `signedPoints` все берут `locale` параметром и передают его в `NumberFormat`
     (`decimalPattern(locale)`, `decimalPatternDigits(locale: locale, …)`,
     `NumberFormat('+#,##0;-#,##0', locale)`). Локаль везде — явный параметр функции,
     не глобальный дефолт.
   - `_ownershipShare` (`player_picker_sheet.dart:672-676`) — доля владения через
     `NumberFormat.decimalPercentPattern(locale: locale, decimalDigits: 1)`, локаль —
     `l10n.localeName` из `_Metrics.build`. Комментарий над функцией объясняет: знак
     процента, пробел перед ним и разделитель дробной части зависят от языка, поэтому
     не склейка.
   - `DataAgeBanner` (плашка «Данные от HH:MM», `mobile/lib/core/widgets/data_age_banner.dart:44-46`)
     — не изменён этим дифом (нет в списке файлов diff d6d44cf...HEAD), но переиспользуется
     новым кодом (`player_picker_sheet.dart:111-112`): вызывает
     `leagueTime.formatTime(fetchedAt, l10n.localeName)` — локаль передаётся явно.
     Проверил, что новое место вызова не завело собственное форматирование в обход этого
     хелпера — не завело.
   - `FormSparkline`/`_SparklinePainter` (`form_sparkline.dart`) — чистый `CustomPainter`
     по числовым координатам, ни строк, ни форматирования чисел/дат нет вовсе; находкой
     по этому классу быть не может.
   - Цена в строке прайс-листа — `Money.parse(price.price).format(l10n.localeName)`
     (`player_picker_sheet.dart:496`) — существующий хелпер `money.dart`, локаль передана.
   Новых мест форматирования без локали в ветке не найдено.

4. **Динамически склеенные ключи.**
   Все подписи по `switch`/константным геттерам ARB (`l10n.fantasyPick*`,
   `l10n.availabilityStatus*` и т.д.), ни одного места вида `t('prefix' + code)` или
   `l10n."$key"` не найдено ни в `enum_labels.dart`, ни в `player_picker_sheet.dart`,
   ни в price_list/players backend-сериализации (бэкенд отдаёт код, метку строит клиент —
   тот же паттерн, что у `matchStatus*`/`position*`, действовавший в проекте и до этой
   задачи).

5. **Заметка администратора (`availability.note` / `manual_note` / `source_note`)
   действительно не выводится в интерфейс.**
   Backend: `backend/apps/catalog/models.py:178,182` — `source_note`/`manual_note`,
   `CharField`, одноязычные свободные поля (не `name_kk/ru/en`). `serializers.py:139` —
   `AvailabilitySerializer.note = serializers.CharField(read_only=True)`: поле уходит в
   ответ API как есть. Проверил mobile сторону целиком: `Availability.note` присутствует
   в сгенерированной модели (`availability.dart`, `availability.g.dart`,
   `availability.freezed.dart`) как обычное поле данных, но ни в `_PlayerCard`, ни где-либо
   ещё в `player_picker_sheet.dart` (или во всём `mobile/lib`) `.note` у объекта
   `Availability` не читается — `grep -rn "\.note\b" mobile/lib` находит только
   сгенерированный код модели и несвязанное поле `note` в
   `features/profile/push_settings_screen.dart` (другая фича, не в дифе этой задачи, к
   `Availability` отношения не имеет). В `_PlayerCard`
   (`player_picker_sheet.dart:693-703`) прямой комментарий: «Заметки администратора здесь
   нет намеренно: она одноязычна и в казахском интерфейсе приехала бы на языке ввода» —
   решение kickoff этапа 6, совпадает с формулировкой в задании. Подтверждаю статус:
   поле в контракте есть, на экран не идёт, точка входа (виджет) проверена целиком, а не
   по фрагменту.

6. **Два казахских термина, совпадающих с русскими (некритичный, известный пункт).**
   `mobile/test/core/l10n/arb_completeness_test.dart:126-127` — исключения
   `'fantasyPickFormLabel'` и `'availabilityStatusSuspended'` на месте. Сверил значения:
   kk/ru у `fantasyPickFormLabel` — `"Форма"`/`"Форма"`, у `availabilityStatusSuspended` —
   `"Дисквалификация"`/`"Дисквалификация"`; en у обоих отличается (`"Form"`, `"Suspended"`),
   то есть исключение не маскирует пропущенный английский перевод. Статус не изменился с
   этапа 6 — подтверждаю, повторно не поднимаю, ждёт подтверждения носителем на UI-ревью
   (не блокер для этого прогона).

## Полнота локалей

- kk: 389 ключей (шаблон)
- ru: 389 ключей
- en: 389 ключей
- Расхождений в составе между языками нет (программная сверка множеств ключей —
  симметрическая разность пустая по всем трём парам).
- Новых ключей всей веткой: 23 (весь прирост — этап 6; этап 7 добавлял и затем сам же
  убрал `fantasyPickDensityToggle`, финальное состояние веток без него).
- Осиротевших ключей нет: каждый из 23 использован минимум один раз вне
  сгенерированного `app_l10n_*.dart`.

## Осознанно не переводится

- `fantasyPickFormLabel` (ru = kk, `"Форма"`) и `availabilityStatusSuspended`
  (ru = kk, `"Дисквалификация"`) — заимствования футбольной терминологии,
  задокументированы исключением в `arb_completeness_test.dart` с обоснованием; en
  отличается. Известный не-блокер, статус подтверждён, ждёт носителя.
- Русский `description` у `TextChoices`/enum в OpenAPI-схеме (`Origin`,
  `PlayerAvailability.Status`) и docstring-копии в сгенерированных Dart-моделях
  (`player_price.dart`, `sort.dart`, `fantasy_series.dart`, `v1_client.dart`,
  `availability_status_enum.dart`, `availability_origin_enum.dart`) — документация
  контракта для разработчиков (Swagger/схема, `///`-комментарии), не пользовательская
  копия; прослежено до рантайм-значений (`toJson`/`toString`), утечки нет.
- `availability.note` (`manual_note`/`source_note` на бэкенде) — одноязычный свободный
  текст администратора/источника; в мобильном UI сознательно не читается ни в одном
  месте (решение kickoff этапа 6, подтверждено чтением `_PlayerCard` целиком и `grep`
  по всему `mobile/lib`).
- Подписи показателей строки (`fantasyPickPointsLabel/FormLabel/OwnershipLabel`) —
  решение заказчика от 2026-09-17 убрало их из видимого `Text`, оставив в
  `Semantics.label` для скринридера; это UX-решение о высоте строки, а не потеря
  перевода — сама строка ARB и её использование не исчезли.
- Диагностические строки рантайм-прогона (`reason:`/`fail()`/`what:` в
  `integration_test/`, `test_driver/`) и тестовые литералы (`find.text`,
  `find.byTooltip`, имя тестовой команды `'QFL E2E'`) — текст для разработчика/тестовые
  данные, не пользовательская копия; статус не изменился с этапа 7.

## Итог

Ни одной новой находки по классам хардкод/неполная локаль/динамический ключ/формат без
локали/склейка/плюрализация за весь диф ветки `feature/QFL-W8-player-data`
(`d6d44cf...HEAD`). Специально проверенное по заданию: полнота трёх локалей (389=389=389,
без расхождений), отсутствие осиротевших ключей после удаления тумблера плотности в
финальной правке этапа 7, изоляция русских `choices`-описаний OpenAPI в doc-комментариях
сгенерированного клиента, форматирование чисел/дат с явной локалью везде, где оно есть в
дифе, и подтверждение, что `note` администратора не выводится в интерфейс. Единственный
открытый пункт — некритичный, ранее известный: два казахских термина-заимствования,
совпадающих с русскими, ждут подтверждения носителем (не блокер).
