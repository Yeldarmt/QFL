# i18n sweep — QFL-W11, этап 4 «Сложность соперника (FDR)»

База сравнения: `git diff d61be3d` + незакоммиченные файлы (этап не коммитился).
Механизм: mobile — Flutter ARB (`mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb`, шаблон `app_kk.arb`, kk по умолчанию); backend — явные поля `name_kk/name_ru/name_en` + `localized_name()` (фолбэк на ru), не modeltranslation. Оба источника взяты из `pipeline.config.md` (`i18n`), не из головы.

## Результат: находок нет

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | — | — | — | — |

Ничего не найдено. Смотрел:

- **ARB-ключ `fantasyOpponentDifficulty`** — заведён во всех трёх словарях:
  `mobile/lib/l10n/arb/app_kk.arb:1029`, `app_ru.arb:266`, `app_en.arb:266`. Плейсхолдер `{level}` типизирован `String` одинаково в трёх файлах. Единственная асимметрия — описание (`@fantasyOpponentDifficulty.description`) есть только в kk-файле (`app_kk.arb:1031`), в ru/en его нет. Это метаданные для переводчиков/тулинга, не пользовательская копия, поэтому находкой не считаю — но стоит дописать для консистентности с соседними ключами (например, `fantasySlotOpponentHomeSemantics`, у которого описание продублировано в ru и en).
- **Использование ключа** — `mobile/lib/features/fantasy/widgets/opponent_label.dart:98`: `AppL10n.of(context).fantasyOpponentDifficulty(level.name)`, обёрнуто в `Semantics.label` и рядом `ExcludeSemantics` на визуальной плашке — цвет не озвучивается, слово озвучивается. Соответствует критерию «сложность озвучивается словом, а не цветом».
- **`level.name`** — не хардкод и не ARB-ключ: это поле контракта `FixtureDifficultyLevel` (`mobile/lib/api/models/fixture_difficulty_level.dart:20`), приходящее с бэкенда уже на языке запроса (см. ниже). Проверил, что нигде рядом (`fixture_difficulty_providers.dart`, `round_opponents.dart`, `_DifficultyBadge`) нет прямых литералов вида `"Қиын"/"Тяжёлый"/"Hard"` — весь текст идёт через `level.name` или через ARB.
- **Backend-источник имени** — `backend/apps/standings/models.py:136-166`, `FixtureDifficultyLevel.name_kk/name_ru/name_en` + `@property name` → `localized_name(name_kk, name_ru, name_en)` (тот же хелпер, что у `StandingZone.name`, `backend/apps/models_base.py:33-40`), фолбэк на `name_ru`, если поле языка запроса пусто. `name_en` у модели `blank=True` — та же фолбэк-стратегия, что и у `StandingZone`, это осознанное решение проекта, не пропуск.
- **`setup_fixture_difficulty` (дефолты команды)** — `backend/apps/standings/management/commands/setup_fixture_difficulty.py:23-29`: все пять уровней заполнены на всех трёх языках без пропусков (`Өте қиын/Очень тяжёлый/Very hard`, `Қиын/Тяжёлый/Hard`, `Орташа/Средний/Average`, `Жеңіл/Лёгкий/Easy`, `Өте жеңіл/Очень лёгкий/Very easy`). Расхождений между языками нет.
- **Сериализатор** — `backend/apps/standings/serializers.py:64-78` (`FixtureDifficultyLevelSerializer`) отдаёт `name` (вычисленное на языке запроса) плюс сырые `name_kk/name_ru/name_en` — контракт покрывает и «текущий язык», и офлайн-нужду клиента; тест `test_config_gives_scale` (`backend/tests/test_standings_difficulty.py`) проверяет `name_kk`/`name_ru` заполнены на всех уровнях ответа `/config/`.
- **OpenAPI** — `docs/openapi.yaml` (диф) содержит `FixtureDifficultyLevel.name_kk/name_ru/name_en` как обязательные поля схемы (`required: [name_kk, name_ru, ...]`), контракт синхронен с моделью.
- **Терминология** — сверил «сложность/қиындық» с существующим словарём: `grep` по `app_kk.arb` не нашёл другого значения, уже занявшего «қиын/қиындық» (единственное вхождение — новый ключ). Слова уровней шкалы (`Орташа`, `Жеңіл`) пересекаются по написанию с `fantasyHomeAverage` (kk: `Орташа` = «среднее» очков тура), но это тот же смысл «среднее/средний» в двух контекстах, использован consistently и не создаёт того же конфликта, что precedent этапа 1 («Бас тарту» vs «Болдырмау» — там было два РАЗНЫХ слова для одного понятия; здесь одно слово для одного и того же понятия «средний» в двух местах). Конфликта не нашёл.
- **Динамические ключи / склейка / ручная плюрализация** — не встретил: подпись — один ARB-ключ с одним плейсхолдером-строкой (готовое имя с бэкенда), никакой конкатенации `t(...) + name + t(...)`.
- **Форматирование без локали** — в дифе этапа нет вызовов `Intl.*`/`toLocaleDateString`/`toLocaleString`; сложность — целое число 1–5 и строка-имя, дат/валют этап не трогает.
- **Мёртвые/осиротевшие строки** — не искал специально (это `dead-code`, не `i18n-sweep`), но при чтении ARB-дифа не увидел ключей, добавленных и не использованных нигде.

## Сводка по языкам
kk: +1 ключ (`fantasyOpponentDifficulty`) + 5 строк данных админки (`setup_fixture_difficulty`).
ru: +1 ключ + 5 строк данных.
en: +1 ключ + 5 строк данных.
Расхождений между языками нет ни в ARB, ни в дефолтах команды, ни в тесте `/config/`.

## Осознанно не переводится
- `name_en` модели `FixtureDifficultyLevel` формально `blank=True` (фолбэк на `name_ru`, как у `StandingZone`) — но в этом этапе дефолты команды `setup_fixture_difficulty` реально заполняют все три языка, так что пустого `name_en` в проде не возникает; отмечаю фолбэк как существующую стратегию проекта, а не пробел этого этапа.
- Внутренние строки (`level`/`code`/номера в БД, ключ `home_difficulty`/`away_difficulty` в JSON-контракте, `difficulty_scales` в контексте сериализатора) — идентификаторы контракта/кеша, не пользовательская копия, не флагую.

## Мелкое, не блокирует
- Дописать `description` в `@fantasyOpponentDifficulty` для `app_ru.arb`/`app_en.arb` — по образцу соседних ключей (`fantasySlotOpponentHomeSemantics`), где описание продублировано во всех трёх файлах. Не находка по критериям скилла (не пользовательская копия), но для консистентности словаря стоит поправить.
