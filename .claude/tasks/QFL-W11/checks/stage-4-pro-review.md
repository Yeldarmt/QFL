# pro-review — QFL-W11, этап 4 «Сложность соперника (FDR)»

Дата: 2026-09-24
Область: `git diff d61be3d` + рабочее дерево (этап не закоммичен на момент прогона).
Стек: backend + mobile одним этапом (шкала без цвета непроверяема на user-review, цвет без
шкалы неоткуда взять — решение kickoff).

Проверено целиком: `backend/apps/standings/models.py` (новая модель `FixtureDifficultyLevel`),
`backend/apps/standings/difficulty.py` (новый, `DifficultyScale`/`scale_for`),
`backend/apps/standings/admin.py` (новый), `backend/apps/standings/migrations/0005_fixturedifficultylevel.py`
(новая), `backend/apps/standings/management/commands/setup_fixture_difficulty.py` (новый),
`backend/apps/standings/serializers.py`, `backend/apps/fantasy/serializers.py` (кеш шкалы в
контексте, `RoundFixtureSerializer`), `backend/config/api_views.py`,
`backend/apps/providers/management/commands/seed_mock.py`,
`backend/tests/test_standings_difficulty.py` (новый), `backend/tests/test_fantasy_series_api.py`,
`docs/openapi.yaml`, `mobile/lib/features/fantasy/widgets/opponent_label.dart` (стал
`ConsumerWidget`), `mobile/lib/features/fantasy/data/round_opponents.dart`,
`mobile/lib/features/fantasy/fixture_difficulty_providers.dart` (новый),
`mobile/lib/api/models/fixture_difficulty_level.dart` (новый, генерируемый),
`mobile/lib/api/models/round_fixture.dart`, `mobile/lib/api/models/config.dart`,
`mobile/lib/api/export.dart`, `mobile/lib/core/theme/app_spacing.dart`,
`mobile/lib/l10n/arb/app_{kk,ru,en}.arb`, все затронутые тесты
(`mobile/test/features/fantasy/opponent_label_test.dart` — новый,
`round_opponents_test.dart`, `squad_field_test.dart`, `share_cards_test.dart`,
`config_provider_test.dart`, `generated_models_test.dart`, `fixtures/config.json`,
`support/fixtures.dart`), `.claude/tasks/QFL-W11/STAGES.md` (этап 4 + решения kickoff).

Дополнительно прочитаны целиком для сверки дедупа и конвенций: `apps/standings/models.py`
(`StandingZone`, образец), `management/commands/setup_standing_zones.py` (образец),
`apps/models_base.py` (`localized_name`), `apps/fantasy/rounds.py` (`RoundSummary`/`summary_of` —
прошлый этап, для проверки отсутствия пересечения), три точки вызова `OpponentLabel`
(`widgets/squad_field.dart`, `widgets/squad_rows.dart`, `widgets/player_panel_sheet.dart`),
`mobile/lib/core/theme/hex_color.dart` (`parseHexColor`/`readableOn`).

Не перепроверялось повторно (принято как есть из прогона оркестратора): ruff 0, mypy --strict 0
(227 файлов), pytest 975 passed, `makemigrations --check` чисто, `flutter analyze` 0,
`flutter test` 638 passed/1 skipped.

## Вердикт: Approve with comments

Сводка по severity: 🔴 0 · 🟠 0 · 🟡 1 · ⚪ 1

## Находки

- 🟡 Minor — `backend/apps/standings/models.py:98-99,160-161` и `:108,166`,
  `backend/apps/standings/management/commands/setup_fixture_difficulty.py` (весь файл) —
  дубль паттерна со `StandingZone`/`setup_standing_zones.py`.
  Проблема: `FixtureDifficultyLevel.contains()` и `.name` дословно повторяют код
  `StandingZone.contains()`/`.name` (тот же range-check, та же формула
  `localized_name(self.name_kk, self.name_ru, self.name_en)`), плюс совпадающий
  `Meta.ordering`/`constraints`-паттерн (`UniqueConstraint` + `CheckConstraint` на
  `position_to >= position_from`). `setup_fixture_difficulty.py` почти построчно повторяет
  скелет `setup_standing_zones.py` (тот же `add_arguments`, та же проверка турнира, тот же
  `update_or_create` по кортежу дефолтов). Это осознанное решение kickoff 2026-09-24
  («Шкала — своей моделью по образцу `StandingZone`», STAGES.md, этап 4) — не блокирую, но по
  общей рубрике дедупа это уже второй экземпляр одного паттерна «место → код/цвет/трёхъязычное
  имя», и он написан копированием, а не переиспользованием.
  Фикс (не обязателен сейчас, к сведению): при появлении третьего такого справочника вынести
  общий абстрактный миксин (`position_from`/`position_to`, `name_kk/ru/en`, `color`,
  `contains()`, свойство `name`) в `apps/models_base.py`, а обе команды-сидера свести к одной
  параметризованной. Сейчас — фиксация технического долга, не требование к этому PR.

- ⚪ Nit — `mobile/test/fixtures/config.json` — переформатирован (пробелы после `:`, потеряна
  метка «no newline at end of file»), к фиче не относится, чистый шум в дифе. Не блокирует.

## Что подтверждено адверсариально (без находок)

- **Кеш шкалы в контексте сериализатора** (`apps/fantasy/serializers.py:112-133`,
  `_difficulty_scale`). Проверено: `self.context` у объявленных полей (`round = FantasyRoundShortSerializer(...)`
  в `MyTeamSerializer`/расшифровке) и у вручную инстанцируемых (`FantasyRoundShortSerializer(item, context=self.context)`
  в `get_rounds`/`get_current_round`) в итоге указывает на ОДИН и тот же словарь корневого
  сериализатора — DRF передаёт `context=` по ссылке (`kwargs.pop('context', {})`), а
  `Field.context` у объявленных полей идёт через цепочку `root._context`. Копия
  `{**self.context, "difficulty": ...}`, которая уходит в `RoundFixtureSerializer`, не мутирует
  родительский контекст ничем, кроме уже проставленного `"difficulty_scales"`. Ключи
  `"difficulty"`/`"difficulty_scales"` больше нигде в кодовой базе не используются (grep пуст) —
  коллизии имён нет. `FantasySeriesSerializer(active_series())` создаётся с новым `context={}`
  на каждый HTTP-запрос (не мутабельный дефолт между вызовами) — кеш не переживает запрос.
  Тест `test_scale_counted_once_per_response` подтверждает ровно один запрос шкалы на восемь
  туров серии. Бага не строится.

- **Перепутанные стороны home/away** в `RoundOpponents.of()`
  (`mobile/lib/features/fantasy/data/round_opponents.dart`) — самая вероятная тихая ошибка
  такого рода (лидеру показать лёгкий матч там, где он тяжёлый). Прошёл по коду и тесту
  `round_opponents_test.dart` («сложность достаётся стороне клуба, а не его сопернику»):
  `home_difficulty` (тяжесть матча ХОЗЯЕВАМ) корректно ложится в `Opponent` под ключом
  `fixture.home`, `away_difficulty` — под `fixture.away`. Не бага.

- **Фильтр `/config/` без турнира.** `FixtureDifficultyLevel.objects.filter(season=season)`
  (`config/api_views.py:82-84`) не фильтрует по турниру — но это повторяет уже существующий
  паттерн `_zones()` в том же файле (тоже без `tournament`), не новая проблема этого этапа.

- **Точки в doc-комментариях генератора.** Dart-модели `fixture_difficulty_level.dart`/
  `round_fixture.dart` содержат странные точки в конце промежуточных строк многострочных
  doc-комментариев («…бэкенд (`difficulty.py`),.») — свёрено с уже смёрженным
  `mobile/lib/api/models/player.dart`, где та же особенность генератора присутствует на старом
  коде. Это существующая особенность OpenAPI-генератора, не хэндмейд-правка и не баг генерации
  именно этого PR.

- Дедуп с прошлыми этапами задачи: список добавлений предыдущих этапов (`apps/fantasy/rounds.py`
  — `RoundSummary`/`summary_of`; mobile `round_summary_repository.dart`, `transfer_diff.dart`,
  `round_summary_providers.dart`, `widgets/header_fact.dart`, `widgets/squad_view_switch.dart`,
  `home_screen.dart`, `transfers_screen.dart`, `widgets/{transfer_confirm_sheet,transfers_header}.dart`,
  `test/support/fantasy_nav.dart`) этим этапом не затронут (`git status` подтверждает), пересечения
  нет.
- Дедуп с `features/standings/data/standing_zones.dart` (`zoneForPosition`) и
  `standings_providers.dart` (`standingZonesProvider`): не дублируется — клиент не считает
  уровень по позиции сам, `fixtureDifficultyProvider` только красит уже готовое число,
  присланное бэкендом (в отличие от `zoneForPosition`, которому клиент передаёт сырую позицию).
- Критерии приёмки этапа (STAGES.md, «Этап 4») сверены построчно с кодом и тестами: одинаковые
  число и цвет на карточке/в списке/в панели — все три места идут через один `OpponentLabel`;
  смена порогов админом меняет цвет без релиза — пороги только в БД, в контракте их нет
  (`FixtureDifficultyLevelSerializer.fields` без `position_from/to`, подтверждено тестом
  `test_config_gives_scale`); отсутствие таблицы даёт `null`, а не «средний» уровень
  (`test_no_standings_no_level`, `test_no_scale_no_level`); сдвоенный тур — своя сложность у
  каждой пары (`test_double_round_keeps_own_difficulty`); подпись шкалы читается на трёх языках
  (ARB `fantasyOpponentDifficulty` заполнен в kk/ru/en); скринридер называет уровень словом, не
  цветом (`_DifficultyBadge` — отдельный `Semantics` с `level.name`, тест «уровень произносится
  словом, а не цветом»).
- §11: правила начисления/пороги — только в БД, не хардкод; локализация — явными полями
  `name_kk/name_ru/name_en`; бизнес-логики во вьюхах нет (расчёт — в `standings/difficulty.py`,
  view только собирает ответ); в Flutter — никакого хардкода цветов/отступов (`AppSpacing.xs`,
  `AppSizes.fixtureDifficulty`, `Theme.of(context)`), новая плашка размером с существующий знак
  очереди замены (переиспользование токена, не новое магическое число); OpenAPI и Dart-клиент
  перегенерированы в одном PR (docs/openapi.yaml + mobile/lib/api/models/* + export.dart).

## Что не проверено (вне области этого прогона)

- Живой контраст плашки на жёлтой форме «Кайрата» и общий рантайм-прогон на эмуляторе —
  предмет отдельного user-review этого же этапа, не статического ревью.
- devtools-verify/figma-compare — skip по конфигу (design_source: none, мобильный контекст).
- i18n-sweep как отдельный прогон — не входит в pro-review, у этапа он в пайплайне обязателен
  отдельным шагом (уже отмечен `stage-4-i18n-sweep.md` в этой же папке).
