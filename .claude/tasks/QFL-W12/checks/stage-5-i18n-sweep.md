# i18n-sweep — QFL-W12, этап 5 «XP-уровни»

База сравнения: `51e051e` → рабочее дерево (+ untracked `levels.py`,
`setup_fantasy_levels.py`, `test_fantasy_levels.py`).

Механизм: mobile ARB `mobile/lib/l10n/arb/{kk,ru,en}.arb` → генерируемые
`app_l10n*.dart` (gitignored, `flutter gen-l10n` при build/test) — по
`.claude/pipeline.config.md`. Бэкенд-локализация имён — явные поля
`name_kk/name_ru/name_en` + `localized_name()` (`backend/apps/models_base.py`),
язык — `django.utils.translation.get_language()` по `Accept-Language`, фолбэк
на русский. Это тот же паттерн, что у `Club`/`StandingZone`/
`FixtureDifficultyLevel` — задача ничего нового не изобрела.

## Результат

Находок нет. Три новых mobile-ключа и бэкенд-имена уровней укладываются в
существующие механизмы без хардкода, пропусков локали или ручной
плюрализации.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|---------------------------|
| — | не найдено | — | — | — |

## Что проверено

**Mobile — три новых ключа во всех трёх ARB:**
- `mobile/lib/l10n/arb/app_kk.arb:2153-2176` — `profileLevelPoints` (ICU-плюрал
  `one`/`other`, формы совпадают — казахский не ставит существительное после
  числительного во множественное; описание объясняет это), `profileLevelToNext`,
  `profileLevelTop`. Метаданные `@…description` есть только в kk-файле —
  соответствует конвенции репо (kk — шаблон).
- `mobile/lib/l10n/arb/app_ru.arb:1126-1128` — те же три ключа, `ru`-плюрал
  полный: `one/few/many/other`.
- `mobile/lib/l10n/arb/app_en.arb:1126-1128` — `one/other`, без метаданных
  (по конвенции).
- Сгенерированные `mobile/lib/l10n/app_l10n_{kk,ru,en}.dart` (gitignored)
  актуальны — `profileLevelPoints/profileLevelToNext/profileLevelTop`
  присутствуют во всех трёх, `flutter gen-l10n` прогнан.

**Экран профиля** `mobile/lib/features/profile/profile_screen.dart:123-161`
(`_LevelTile`): все три пользовательские строки идут через `l10n.*`, ни одного
литерала. `Text(level.name)` — не хардкод: `level.name` приходит с бэкенда уже
локализованной строкой (см. ниже), клиент её не собирает и не выбирает из
трёх полей. Плюрал получает `int` (`level.totalPoints`, `next -
level.totalPoints`), без ручного `n == 1 ? … : …`. Форматирования дат/чисел
без локали (`Intl.*`, `toLocaleString`) в дифе нет вовсе — задача их не
трогает.

**Бэкенд — названия уровней** `backend/apps/fantasy/models.py`
(`FantasyLevel.name`) — свойство переиспользует `localized_name()`
(`backend/apps/models_base.py:33-40`), тот же фолбэк-на-ru, что у остальных
локализуемых сущностей проекта. `name_kk` обязателен (`blank=False` в отличие
от `LocalizedNameModel`, где кк может быть пуст для сущностей без казахского
источника у провайдера) — здесь источника нет, названия придумывает продукт,
поэтому кк обязателен так же, как ru.

`backend/apps/fantasy/management/commands/setup_fantasy_levels.py:26-31`
(`DEFAULT_LEVELS`) — все пять уровней заполнены во всех трёх языках, включая
английский (комментарий в коде явно объясняет: пустой `name_en` иначе
показал бы русское слово через фолбэк `localized_name`). Проверено тестом
`backend/tests/test_fantasy_levels.py::test_setup_command_is_idempotent`
и `::test_level_name_follows_interface_language` (кк/ру/ен по
`translation.override`) — расхождений нет.

`backend/apps/accounts/serializers.py:64-97` (`AccountLevelSerializer`,
`MeSerializer.get_level`) — отдаёт и `name` (на языке запроса), и три сырых
поля `name_kk/name_ru/name_en`; клиент (см. `mobile/lib/api/models/
account_level.dart`) их не трогает, использует только `name` — расхождения
между «что бэкенд предлагает» и «что клиент реально показывает» нет.
`test_me_returns_level` в `backend/tests/test_fantasy_levels.py` фиксирует
контракт по всем полям.

**Казахские глифы** — сверены кодовые точки в новых строках:

| Строка | Глифы | U+ |
|---|---|---|
| `ұпай` | ұ | U+04B1 |
| `Келесі деңгейге` | і, ң | U+0456, U+04A3 |
| `Ең жоғары деңгей` | ң, ғ, ң | U+04A3, U+0493, U+04A3 |
| `Негізгі құрам` | і, і, қ, ұ | U+0456, U+0456, U+049B, U+04B1 |
| `Жұлдыз` | ұ | U+04B1 |
| `Аңыз` | ң | U+04A3 |

Мойибейка/похожих кириллических подмен не найдено. `Резерв` и `Капитан` (1-й
и 3-й уровни) не содержат специфичных казахских букв — это ожидаемо:
международные заимствования, идентичные в kk и ru (`name_kk == name_ru`
дословно в `setup_fantasy_levels.py:27,29`), а не забытый перевод — см. ниже.

## Сводка по языкам

- kk: +3 ключа (mobile) + 5 названий уровней (backend)
- ru: +3 ключа (mobile) + 5 названий уровней (backend)
- en: +3 ключа (mobile) + 5 названий уровней (backend)

Расхождений между языками нет — по всем трём спискам счёт одинаковый, орфанных
ключей (есть в ARB, не используются в коде) не найдено.

## Осознанно не переводится

- `name_kk == name_ru` для уровней «Резерв» (1) и «Капитан» (3) в
  `setup_fantasy_levels.py` — общеупотребимые в казахском спортивном обиходе
  заимствования, набор согласован заказчиком 2026-09-25 (комментарий в файле).
  Это не пропуск перевода: это осознанный выбор словаря, вне области i18n-sweep
  (проверка терминологии — не наша методология).
- Тексты в `mobile/test/support/fixtures.dart` (`accountLevel()`, `me()`) и
  `backend/tests/test_fantasy_levels.py` (`LEVELS`, `"Уровень {level}"`,
  `"Level {level}"`) — тестовые фикстуры, не пользовательская копия.

## Дополнение после stage-check 2026-09-25

Пункт «`name_kk == name_ru` для «Резерв» — заимствование, вне области проверки» пересмотрен и
закрыт правкой: первая ступень по-казахски стала «Қосалқы құрам». Основание — не вкус, а
словарь самого приложения: ключи `pointsBench` и `errorSquadBench` в `app_kk.arb` уже называют
скамейку «қосалқы құрам», и вместе со второй ступенью получается пара из терминологии игры.
Русское «Резерв» и английское «Reserve» оставлены. Совпадение `name_kk == name_ru` осталось
только у «Капитан» — в казахском это то же слово.
