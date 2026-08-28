# Pro-review — QFL-W1, этап 2 «модели справочной части»

База сравнения: `git diff 08d61eb` (коммит этапа 1) + untracked. Область: `backend/apps/models_base.py`
(новый), `backend/apps/{catalog,matches,standings,accounts,devices}/models.py` + их
`migrations/0001_initial.py`, `backend/config/settings/base.py`, `backend/pyproject.toml`,
`backend/tests/test_catalog_models.py`, `backend/tests/test_matches_models.py`.

Прочитаны целиком все изменённые/новые файлы. Прогнаны команды из конфига (контейнер `web`):
`ruff check .` — чисто; `ruff format --check .` — 42 файла отформатированы; `mypy .` — 0 ошибок
(42 файла); `pytest -q` — 15 passed (7+6 новых + 2 smoke, дублей нет); `makemigrations --check
--dry-run` — без изменений; `migrate --check` на dev-БД — без дрейфа. Дополнительно проверено
напрямую в Postgres: GIN-индексы `*_ext_gin` реально созданы (`USING gin`) на всех семи
справочных таблицах (`team`, `player`, `stadium`, `tournament`, `device`, `match`, `standing`).

## Проверка критериев приёмки этапа

| Критерий | Статус |
|---|---|
| `makemigrations --check --dry-run` без изменений | ✅ |
| `migrate` на чистой БД без ошибок | ✅ (миграции применены без дрейфа; pytest-django поднимает чистую тестовую БД на каждый прогон — 15/15 green) |
| Повторное событие отклоняется констрейнтом | ✅ `matchevent_dedup` (match, event_type, minute, player), тест `test_duplicate_event_is_rejected_by_database` |
| `external_ids` под GIN-индексом | ✅ подтверждено в `pg_indexes` напрямую |
| У клуба три `name_*`, `name_kk` обязателен | ✅ `CheckConstraint(~Q(name_kk=""))`, тест `test_team_requires_kazakh_name` |
| У игрока `name_kk` пуст, не заполнен русской формой | ✅ тест `test_player_kazakh_name_stays_empty_instead_of_russian_fallback` |
| Нерезолвящееся событие не сохраняется молча | ✅ на уровне модели: `player` NOT NULL, тест `test_event_without_player_is_rejected` подтверждает IntegrityError (сам резолвер — этап 3/ingest, вне скоупа) |
| `mypy .` — 0 ошибок | ✅ |

Три самостоятельных решения агента (`accounts.User` заведён заранее, схема/тренер — поля на
`Match`, отсутствие `logo_url`/`photo_url`) — обоснованы в docstring'ах, согласуются с §5.2/§11
ТЗ и с `pipeline.config.md` (`icons: — логотипы/фото в репо не кладутся`), возражений нет.

## Findings

🟠 **Major** — `backend/apps/matches/models.py` (весь файл: `Match`, `Lineup`) — три поля из
кикоff-решения этапа не замаплены, без следа в коде или журнале.
  Проблема: `STAGES.md` (блок «Решения kickoff», этап 2) явно фиксирует: «Мапим сразу и то, что
  источник даёт сверх ТЗ: `referee`, `protocol_url`, `is_technical`, `half`, `live_phase`,
  `is_schedule_tentative`, `visitors`, `zone`, `form`, `position_change`, `formation`,
  `kit_color`, `field_position`, `is_captain». Добавлять поля потом дороже». Из 14
  перечисленных полей в модели нет `protocol_url` и `live_phase` — ни в `Match`, ни где-либо
  ещё (`grep -rn "protocol_url\|live_phase\|kit_color"` по `apps/` — пусто), и `kit_color`
  (per-match цвет формы команды — не то же самое, что `Team.primary_color/secondary_color`,
  которые про фирменный стиль клуба, а не про то, в какой форме команда вышла в конкретном
  матче). `is_technical` тоже отсутствует как отдельное поле, но это можно списать на
  консолидацию в `Match.Status.TECHNICAL_DEFEAT` — приемлемая эквивалентная реализация. А вот
  `protocol_url` и `kit_color` не имеют вообще никакого эквивалента в модели, и это прямое
  расхождение с зафиксированным и явно обоснованным решением («добавлять поля потом дороже» —
  ровно тот случай, который решение должно было предотвратить). Ни в коде, ни в журнале
  `STAGES.md` нет пометки, что эти поля осознанно отложены.
  Фикс: либо добавить `protocol_url = models.URLField(blank=True)` на `Match` и
  `kit_color = models.CharField(max_length=7, blank=True)` на `Lineup` (или на пару
  `Match`+`team`, если тред нужен на уровне матча, а не игрока) новой миграцией, либо, если
  решение по факту реализации — оставить их вне скоупа, дописать это в `STAGES.md` (блок
  решений этапа 2 или журнал) с причиной, чтобы решение и код не расходились молча.

🟡 **Minor** — `backend/apps/devices/models.py:28` — `Device.language` не валидируется choices.
  Проблема: `Device.language = models.CharField(max_length=2, default="kk")` без `choices`, в
  отличие от `accounts.User.language`, у которого те же три языка объявлены как
  `choices=[("kk", ...), ("ru", ...), ("en", ...)]`. Ничего не мешает записать в БД
  `language="xx"` — рассинхрон с `LANGUAGES` в settings (`kk/ru/en`) не поймается ни на уровне
  модели, ни в админке (выпадающий список не появится).
  Фикс: добавить те же `choices` из `User.language` (или вынести общий `LANGUAGE_CHOICES` в
  `models_base.py`, раз паттерн повторяется дважды).

⚪ **Nit** — `backend/apps/catalog/models.py:39-43,52-53` — `Stadium.city`/`city_kk` и
  `Team.city`/`city_kk` дублируют друг друга для клуба со своим стадионом (обычно город клуба
  == город его стадиона). Не блокер: у клуба физически может не быть домашнего стадиона в
  системе (`stadium` nullable) или город клуба административно отличаться от города арены —
  оставляю на усмотрение, дублирования не выношу в must-fix.

## Вердикт

**Approve with comments.**

Что сделано хорошо: абстрактные миксины (`TimestampedModel`/`ExternalIdsModel`/
`LocalizedNameModel`) чисто переиспользованы во всех пяти приложениях без дублирования кода;
NOT NULL на `MatchEvent.player` и его обоснование через `NULL != NULL` — грамотно поймано и
закрыто тестом именно на уровне БД, а не только домена; миграции 1:1 соответствуют моделям;
comments и docstring'и последовательно объясняют «почему», а не пересказывают код; тесты бьют
именно по критериям приёмки, а не для галочки. Все прогнанные команды зелёные, отклонений от
baseline 0/0 нет.

Главный риск — единственный Major: два поля источника (`protocol_url`, `kit_color`),
явно обещанные к маппингу в kickoff-решении этапа, тихо выпали из реализации без записи в
`STAGES.md`. Само по себе не ломает критерии приёмки этого этапа, но откатывает назад
именно то решение, которое было принято специально, чтобы не откладывать такие поля —
следует либо добавить поля, либо явно задокументировать отказ.

Проверено: все изменённые/новые файлы целиком; ruff/ruff format/mypy/pytest/makemigrations
--check в контейнере `web`; `migrate --check` и наличие GIN-индексов напрямую в Postgres;
сверка моделей и миграций 1:1; сверка с кикоff-решениями и инвентарём этапа 1 (дублей с
`probe_source.py`/`data-audit.md` нет).
