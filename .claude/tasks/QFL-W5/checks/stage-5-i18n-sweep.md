# i18n-sweep — QFL-W5, этап 5 «Лиги»

База сравнения: `git diff a01f2d4` + untracked-файлы этапа (`git status`).

Механизм проекта (из `pipeline.config.md` и уточнения промпта): backend не отдаёт пользователю
текст — только машинный код отказа `{code, detail, fields}` (`config/exceptions.py`); подпись
клиент собирает из ARB (`mobile/lib/l10n/arb/{kk,ru,en}`, kk по умолчанию). Локализуемые
названия — явными полями `name_kk/name_ru/name_en`. Русский текст в `detail`, докстринках,
админке, логах — норма, не находка.

## Результат: находок нет

Прошёл три пункта из промпта плюс общий проход по дифу — хардкода пользовательской копии,
неполных локалей, динамических ключей, ручной плюрализации и склейки не обнаружено.

## 1. Коды отказа этапа — все уходят машинным кодом

| Код | Класс исключения | Механизм | Подтверждено тестом |
|---|---|---|---|
| `league_code_invalid` | `LeagueCodeError(FantasyError)`, `backend/apps/fantasy/leagues.py:57` | `DomainError.code` → `qfl_exception_handler` кладёт в `response.data["code"]` | `backend/tests/test_fantasy_leagues_api.py:195` |
| `league_foreign_series` | `LeagueForeignSeriesError(FantasyError)`, `leagues.py:67` | то же | `test_fantasy_leagues_api.py:290` |
| `league_full` | `LeagueFullError(FantasyError)`, `leagues.py:76` | то же | `test_fantasy_leagues_api.py:251` |
| `league_not_found` | `NotFound(..., code="league_not_found")`, `backend/apps/fantasy/views.py` (`LeagueStandingsView._league`) | не `DomainError`, а обычный DRF `NotFound` с явным `code=` — тот же приём, что уже используется в `_round_by_number`; `_code_of()` читает `ErrorDetail.code` из `response.data["detail"]` | `test_fantasy_leagues_api.py:443` (докстрока подтверждает намеренное совпадение кода с несуществующей лигой — не даёт отличить «нет лиги» от «нет доступа») |

Русские строки-аргументы (`"Код приглашения не указан."`, `"В мини-лиге уже {N} участников."` и
т.п.) уходят только в `detail` — по правилам проекта это пояснение для разработчика/админки,
не пользовательская копия; клиент подписи по нему не строит. Путей, где пользователь получил бы
голый русский текст без кода, не найдено — все четыре кода проходят через
`qfl_exception_handler`, который либо берёт `DomainError.code`, либо явный `code=` у DRF-исключения.

## 2. Имя лиги: `name: null` подтверждено на всех путях

- Модель: `FantasyLeague.__str__` (`models.py`) собирает подпись для админки/логов
  (`f"Клубная лига: {self.team}"` / `f"Общая лига: {self.series}"`) — это не сериализатор,
  наружу не уходит.
- Констрейнт `fantasyleague_mini_fields_only` (`models.py`) гарантирует на уровне БД: у
  общей/клубной лиги `name=""`, `owner=NULL`, `invite_code=""`; заполнены они только у мини-лиги.
- Сериализатор: `LeagueSerializer.get_name()` (`serializers.py`) — `obj.league.name or None`,
  поле объявлено `type: [string, null]` в `docs/openapi.yaml` (компонент `League`, `required:
  [... , name]` — поле обязательное, но допускает `null`).
- Путь `GET /fantasy/leagues/` (`LeagueListCreateView.get`) и `POST /fantasy/leagues/join/`
  (`LeagueJoinView.post`) отдают `LeagueSerializer` через один и тот же `league_services.card_of` /
  `leagues_of` — общая точка сборки, второй независимой ветки, где могла бы просочиться строка,
  нет.
- `POST /fantasy/leagues/` создаёt только мини-лигу (`create_mini_league`) — там `name` пользовательский
  и ожидаемо непустой, это не нарушение решения (решение касается общей/клубной).
- `GET /fantasy/leagues/{id}/standings/` (`LeagueStandingsView`) вообще не сериализует лигу —
  отдаёт только `LeagueStandingSerializer` (место/очки/ссылка на команду), имени лиги в ответе
  нет структурно.
- Значения `LeagueKindEnum` (`global`/`mini`/`club`) на проводе — литералы, не текст; Russian-описания
  в `docs/openapi.yaml` (`* 'global' - Общая` и т.п.) — автосгенерированные Swagger-описания
  enum'а из `TextChoices.label`, попадают только в схему документации, не в тело JSON-ответа —
  это не находка (справочный текст для разработчика, тот же класс, что и `detail`).

Названия клуба (`club`) сериализуются `TeamShortSerializer` (`apps/catalog/serializers.py:85`),
которая отдаёт `name_kk`, `name_ru`, `name_en` (плюс agregate `name`) — все три языка присутствуют
на каждом пути, где встречается `club` (список лиг, создание, вступление; в `standings` клуба
лиги нет вовсе, там `team` — это `FantasyTeam` пользователя через `TeamRefSerializer`, а не клуб,
и это ожидаемо: `TeamRefSerializer` отдаёt только `id/name` — имя фэнтези-команды, пользовательский
ввод, не локализуемый контент, как и username).

## 3. Dart: `LeagueKindEnum` — подписей нет, и это осознанно

- `enum_labels.dart`: `KindEnum` → `TournamentKindEnum` — переименование only, старые ключи ARB
  (`tournamentKindLeague`, `tournamentKindCup`) не тронуты и присутствуют во всех трёх словарях
  (`app_kk.arb:175-180`, `app_ru.arb:55-56`, `app_en.arb:55-56`) — расхождений нет.
- Тест `enum_labels_test.dart` обновлён синхронно с переименованием (`TournamentKindEnum.values`,
  фолбэк на `$unknown`) — покрытие не потеряно.
- Новый `mobile/lib/api/models/league_kind_enum.dart` (сгенерирован из `LeagueKindEnum` в
  `docs/openapi.yaml`) — сгенерированный файл, `label()`-расширения под него в `enum_labels.dart`
  нет.
- Проверил, используется ли `LeagueKindEnum` где-то за пределами сгенерированных моделей
  (`league.dart`, `league.freezed.dart`, `league.g.dart`): нет. `mobile/lib/features/leagues/leagues_screen.dart`
  — экран-заглушка с W3 (`ComingSoonView`), не тронут этим этапом и `LeagueKindEnum` не читает.
  Экранов лиг, которые показывали бы вид лиги пользователю, на этой неделе нет (W6 по плану).
- Вывод: отсутствие подписи — не «неполная локаль», а честный пропуск неиспользуемого пока
  enum'а. Флагать как находку не стал: подписи понадобятся, когда появится экран (W6), заводить их
  сейчас означало бы держать в ARB ключи без потребителя (обратный случай из п.2 методологии —
  «ключ есть, но нигде не используется»).

## Сводка по языкам

Новых пользовательских ключей этот этап не добавил (единственное изменение в ARB-области — не
менялись сами `.arb`-файлы; менялось только имя Dart-типа над существующими ключами). kk/ru/en
синхронны на всех трёх ключах, которых коснулось переименование (`tournamentKindLeague`,
`tournamentKindCup`, плюс уже существовавший `navLeagues`) — 0 добавлений, 0 расхождений,
0 висящих неиспользуемых ключей.

## Осознанно не переводится

- `detail` в `{code, detail, fields}` — пояснение для разработчика/админки, русский текст норма
  проекта (см. `config/exceptions.py`, докстрока).
- Docstring-тексты в `leagues.py`, `models.py`, `views.py`, `serializers.py` — комментарии, не
  копия.
- `LeagueKindEnum`/`FantasyLeague.Kind` Russian-labels в `docs/openapi.yaml` — только описание
  enum'а для Swagger, не тело ответа.
- `LeagueKindEnum` (Dart) без `label()`-расширения и ARB-ключей — экранов-потребителей на этой
  неделе нет (W6), заводить подписи преждевременно.
- `FantasyLeague.__str__` (Russian, "Клубная лига: …" / "Общая лига: …") — только для админки/логов,
  наружу в API не сериализуется.
- Имя фэнтези-команды пользователя (`TeamRefSerializer.name`, `LeagueCreateSerializer.name`) —
  пользовательский ввод, не локализуемый контент.

## Что смотрел

`git diff a01f2d4` + untracked этапа: `backend/apps/fantasy/{leagues.py (new), models.py,
serializers.py, views.py, urls.py, admin.py}`, `backend/config/exceptions.py` (не менялся в этом
дифе, но проверил механизм), `backend/tests/test_fantasy_leagues_api.py` (new),
`docs/openapi.yaml` (секции League*), `mobile/lib/core/l10n/enum_labels.dart`,
`mobile/test/core/l10n/enum_labels_test.dart`, `mobile/lib/api/models/{league*,tournament_kind_enum,kind_enum(removed)}.dart`,
`mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb`, `mobile/lib/features/leagues/leagues_screen.dart`
(контекст, не в дифе), `apps/catalog/serializers.py` (`TeamShortSerializer`, контекст).
