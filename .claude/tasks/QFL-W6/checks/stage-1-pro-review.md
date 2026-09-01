# QFL-W6 · этап 1 «Фундамент — доменные ошибки, подписи кодов, деньги» — pro-review

Область: рабочее дерево vs `HEAD` (`bcfbea2`), только `mobile/`. Файлы этапа прочитаны целиком:
`core/api/api_exception.dart`, `core/l10n/error_labels.dart` (+ эталон `core/l10n/enum_labels.dart`),
`core/money/money.dart`, `core/widgets/load_failure_view.dart` (+ `status_view.dart`),
`l10n/arb/app_{kk,ru,en}.arb`, все 4 тестовых файла, `retry_policy.dart`, `cache_first_load.dart`,
`live_polling.dart` (радиус изменения `ApiException`).

## Находки

Критичных, мажорных и минорных находок нет.

⚪ Nit — `mobile/lib/l10n/arb/app_kk.arb:562-564` — перед первым новым ключом (`errorSquadSize`)
стоят две пустые строки подряд, тогда как остальной файл везде использует ровно одну пустую
строку как разделитель секций (`grep -c "^$"` — только это место с двойным пропуском; в
`app_ru.arb`/`app_en.arb` разделитель одинарный). Косметика, `flutter analyze`/`gen-l10n`
не задеты. Фикс: убрать одну пустую строку.

## Что проверено адверсариально (опровергнуть не удалось)

- **Реестр кодов ошибок против бэкенда** — самостоятельно прогнал `grep default_code=` и
  `code="…"` по `backend/apps` и `backend/config` (не поверил комментарию в файле). Полный
  список бэкенда: 28 предметных кодов (`squad_size`, `squad_bench`, `squad_duplicate`,
  `squad_scheme`, `squad_invalid`, `formation_invalid`, `player_not_in_series`,
  `budget_exceeded`, `club_limit`, `team_not_found`, `team_exists`, `squad_hidden`,
  `round_not_found`, `round_foreign_series`, `round_locked`, `series_not_started`,
  `chip_unavailable`, `chip_spent`, `league_code_invalid`, `league_foreign_series`,
  `league_full`, `league_not_found`, `phone_invalid`, `sms_quota_exceeded`, `code_expired`,
  `code_invalid`, `apple_token_invalid`, `invalid_parameter`) + 4 запасных
  (`error`/`FALLBACK_CODE`, `domain_error`, `fantasy_error`, `account_error`) — ровно то, что
  лежит в `error_labels.dart`/ARB/тесте `error_labels_test.dart`. Пропусков и лишних кодов нет.
- **`error_labels.dart` vs эталон `enum_labels.dart`** — тот же приём: явный `switch`, ключ не
  склеивается из кода, fallback на общую подпись через `l10n.unknownCode`-аналог (`errorGeneric`).
  Манера не заведена вторая.
- **`Money`** — контракт `decimal_places=1` подтверждён по `docs/openapi.yaml`
  (`budget`/`budget_left`: `^-?\d{0,5}(?:\.\d{0,1})?$`, `price`: `^-?\d{0,3}(?:\.\d{0,1})?$`).
  Арифметика (`+`/`-`/сравнения) целочисленная над `tenths`, `toString()` тоже целочисленный —
  накопленной ошибки double нет ни в разборе, ни при выводе на бэкенд. `format()` делит
  `tenths/10` в double только для показа и с фиксированным одним знаком — двоичная погрешность
  не всплывает при округлении до 1 знака. Проверил краевые случаи: `-0.0` → `Money.zero`,
  пробелы обрезаются, `12,5`/`12.55`/`1e3`/`.5` отклоняются `tryParse`. Новый пакет не добавлен
  (intl уже был в `pubspec.yaml`), других реализаций денег в `mobile/lib` нет — дублирования нет.
- **`ApiDomainError` / `_domainErrorOf` / `_fieldsOf`** — HTML-тело, пустое тело, `code` не
  строкой/пустой строкой, `fields` не словарём — ни одна ветка не бросает, откат к
  `ApiBadStatus`/`ApiNotFound` корректен; подтверждено тестами и повторной проверкой логики.
  404 с доменным кодом (`round_not_found`) не проглатывается `ApiNotFound` — код важнее статуса,
  как и требует критерий приёмки.
- **Радиус изменения `ApiException`** (sealed-класс, новый вариант) — нашёл всех потребителей
  (`retry_policy.dart`, `cache_first_load.dart`, `live_polling.dart`, `load_failure_view.dart`).
  Ни один не делает исчерпывающий `switch` по вариантам — все через `is`/generic catch, поэтому
  новый вариант не ломает компиляцию и корректно НЕ ретраится (`retryNetworkFailures` не считает
  `ApiDomainError` сетевым сбоем — верно: ретраить отказ по правилу бессмысленно). Экраны,
  которые уже используют `LoadFailureView` (`standings_screen`, `team_screen`, `player_screen`,
  `matches_screen`, `match_screen`), получают новую ветку бесплатно и без регрессии старой
  (`isOffline`-логика не тронута).
- **Бизнес-логика в виджете** — ветвление по типу ошибки в `LoadFailureView` признано
  презентационным (не начисление очков/валидация состава), паттерн уже существовал до этого
  диффа (`isOffline` был там же) — не новое нарушение.
- **i18n** — ни одной пользовательской строки вне ARB: единственная нелокализованная строка —
  `FormatException` в `Money.parse` (`Не сумма контракта: «$source»`) — это developer-facing
  исключение, не показывается пользователю; в кодовой базе есть прямой прецедент такого же рода
  (`matches_providers.dart:112`, `throw StateError('Матчи тура читаются...')`) — конвенция уже
  принята проектом, не нарушение.
- **Прогон команд из `pipeline.config.md`**: `flutter analyze` — 0 issues (совпадает с
  заявленным). `flutter test` — 219 passed, 1 skipped (совпадает: подтверждено собственным
  прогоном, не только словами из промпта). `flutter gen-l10n` проходит без ошибок на всех трёх
  ARB, сгенерированные геттеры (`errorSquadSize` и т.д.) резолвятся — иначе `analyze` не был бы
  чист.
- **Дубли ARB** — количество ключей: kk 317 записей (перевод+`@description`), ru/en по 159
  (без `@description`, как и во всём остальном файле) — консистентно с существующей структурой
  файла, не новая аномалия.

## Вердикт

**Approve.** Реестр кодов ошибок сверен построчно с бэкендом и совпадает без пропусков (главный
риск этапа по формулировке задачи), `Money` обоснованно без пакета и арифметически точен,
`error_labels.dart` следует эталону `enum_labels.dart`, sealed-класс `ApiException` расширен без
регрессии для всех текущих потребителей. `flutter analyze`/`flutter test` прогнаны лично и
совпадают с заявленным (0 issues; 219/1 skipped). Единственное замечание — косметическое
форматирование ARB (nit), блокером не является.
