# i18n sweep — QFL-W9, этап 7 «Демо №1 в КФФ»

База сравнения: `2410d37` → рабочее дерево (включая неотслеживаемые
`mobile/integration_test/support/team_flow.dart`,
`mobile/test/features/fantasy/my_team_request_test.dart`).

Механизм проекта (`.claude/pipeline.config.md`, поле `i18n`): mobile — ARB
`mobile/lib/l10n/` (kk/ru/en, казахский по умолчанию), backend — явные поля
`name_kk/name_ru/name_en` (не modeltranslation). Отдельно для API-ошибок
действует собственный договор (не в конфиге, вычислен по коду): бэкенд кладёт
в `detail` **русский текст только для разработчика/логов**, клиент никогда
его не показывает, а переводит машинный `code` через
`mobile/lib/core/l10n/error_labels.dart`. Подтверждено:
`backend/config/exceptions.py` — `help_text` поля `detail` дословно:
«Пояснение для разработчика и админки. Пользователю не показывается: текст
русский, а интерфейс по умолчанию казахский», и тем же принципом описаны
все существующие `AccountError`-подклассы в `backend/apps/accounts/errors.py`.

## Находки

Хардкода пользовательской копии, неполных локалей, динамических ключей,
форматирования без локали, склейки перевода из кусков или ручной
плюрализации в этом дифе не найдено.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | нет находок | — | — | — |

## Проверено особо (по запросу)

**1. `backend/apps/accounts/views.py:107`** —
`raise InvalidToken("Пользователя этого токена больше нет") from None`.
Строка **не является пользовательской копией** и не флагуется:
- `InvalidToken` из `rest_framework_simplejwt` несёт свой `default_code =
  "token_not_valid"` — тест `test_refresh_of_a_deleted_user_is_refused_not_broken`
  (`backend/tests/test_accounts_auth_api.py`) подтверждает, что в ответе
  `code == "token_not_valid"`, ровно как у соседнего кейса «мусорный токен»
  чуть выше в том же файле теста.
- Мобильный клиент (`error_labels.dart`) выбирает подпись из ARB **по `code`**,
  а `detail` вообще не читает и не показывает — это задокументированный
  договор проекта (см. цитату из `config/exceptions.py` выше), а не пробел
  этого этапа.
- Соседние доменные отказы аккаунтов (`backend/apps/accounts/errors.py`:
  `PhoneInvalidError`, `SmsQuotaExceededError`, `CodeExpiredError`,
  `CodeInvalidError`, `AppleTokenInvalidError`) оформлены тем же способом —
  русский текст в исключении, машинный `default_code` для клиента.
  Новая строка полностью соответствует этому паттерну.
- Значит `token_not_valid` уже есть переводом в клиенте (`errorGeneric`/общая
  ветка `knownLabel` — код `token_not_valid` не входит в реестр известных, но
  это существующее пред-W9 поведение simplejwt, не введено этим этапом, и
  ведёт себя как «незнакомый код → общая подпись» — задокументированная
  стратегия `label()`). Вне скоупа этапа 7.

**2. `backend/apps/providers/management/commands/seed_mock_media.py`** —
строки `self.stdout.write(...)`, `help = "..."`. Это вывод для
разработчика/оператора стенда, не пользовательский интерфейс, локализации не
требует. Сверено со всеми соседними management-командами репозитория
(`seed_mock.py`, `setup_team_genitives.py`, `setup_team_kits.py`,
`seed_fantasy_prices.py`, `seed_fantasy_rivals.py`, `setup_fantasy_leagues.py`,
`setup_fantasy_rounds.py`, `setup_fantasy_schedule.py`, `setup_scoring_rules.py`,
`backfill_season.py`, `setup_ingest_schedule.py`, `setup_standing_zones.py`) —
все без исключения пишут `help`/`stdout.write` на русском, без i18n-обёртки.
Новый код единообразен с проектной конвенцией.

**3. `mobile/integration_test/`** (код прогона, не интерфейс — сам по себе не
флагуется). Проверено, что сценарий сравнивает экран через `AppL10n`, а не
зашитый текст:
- `team_flow.dart`: `find.byTooltip(l10n.fantasyEmblemChange)`,
  `find.text(l10n.fantasyEmblemTitle)`, `find.text(l10n.fantasySave)`,
  `find.text(l10n.fantasyEmblemSaved)` — все подписи идут из `AppL10n`.
- `player_picker_flow_test.dart`: `find.text(l10n.fantasySaved)`,
  `find.byTooltip(l10n.shareAction)`, `find.text(l10n.shareFailed)`,
  `l10n.navMatches` — тоже все из `AppL10n`.
- `picker_flow.dart`: `openTab(tester, l10n.navFantasy)` /
  `openTab(tester, label)` — рефакторинг сузил дублирование, подпись
  по-прежнему приходит параметром из `AppL10n`, не зашита.
- Единственные литералы в этих файлах — имена сценариев (`testWidgets(...)`),
  тексты `reason:`/`fail(...)` (сообщения для разработчика при падении теста)
  и тестовые данные (`'QFL E2E'`, `'Менің командам'` в
  `my_team_request_test.dart` — тело запроса, а не интерфейс). Всё это —
  внутренние идентификаторы/диагностика, не пользовательская копия, не
  флагуется по методологии.

## Прочий диф этапа

- `mobile/lib/core/widgets/club_logo.dart`,
  `mobile/lib/core/widgets/player_avatar.dart` — добавлен `frameBuilder`,
  никакой новой копии, только логика фолбэка на монограмму/силуэт.
- `mobile/lib/features/fantasy/data/my_team_repository.dart`,
  `mobile/lib/features/fantasy/my_team_providers.dart` — только сигнатуры и
  комментарии, пользовательской копии нет.
- `backend/apps/providers/mock.py`, `backend/apps/providers/stand_media.py`,
  `backend/tests/test_stand_media.py` — логика стенда логотипов, докстроки и
  комментарии на русском (проектная норма для комментариев/документации), в
  API/интерфейс не уходят.

## Сводка по языкам

Диф этапа не тронул ни один ARB-словарь. Проверка целостности вне скоупа
этапа (для полноты): `app_kk.arb`, `app_ru.arb`, `app_en.arb` — по 413
ключей в каждом, набор ключей совпадает во всех трёх языках. Расхождений,
внесённых этим этапом, нет: kk +0, ru +0, en +0.

## Осознанно не переводится

- `detail` в конверте ошибки API (`{code, detail, fields}`) — весь текст
  всегда русский и никогда не показывается пользователю; это архитектурное
  решение проекта (`backend/config/exceptions.py`), а не упущение этого
  этапа. Новая строка `"Пользователя этого токена больше нет"` — часть того
  же класса.
- Вывод management-команд (`self.stdout.write`, `help=`) во всём
  `backend/apps/*/management/commands/` — инструмент разработчика/оператора,
  без i18n по всему репозиторию, включая изменённую в этом этапе
  `seed_mock_media.py`.
- Тексты сообщений `reason:`/`fail(...)` и имена `testWidgets` в
  `integration_test/` и `test/` — диагностика для разработчика при падении
  прогона, не интерфейс.
