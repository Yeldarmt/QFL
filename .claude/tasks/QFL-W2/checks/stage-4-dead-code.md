# Dead-code — QFL-W2, этап 4 (API-слой: сериализаторы, вьюхи, роутер, пагинация, `/config/`)

База сравнения: `git diff f8d7310` (коммит этапа 3) + untracked-файлы этапа 4.

## Результат

**0 удалить / 0 под вопросом.** Осиротевшего кода из-за этого дифа не найдено — всё,
что диф добавил или заменил, вычитывается либо новым API-слоем, либо тестом.

## Что смотрел по пунктам задания

1. **Перенос дефолтов зон в `standings/0004_default_standing_zones.py`.**
   Миграция импортирует `DEFAULT_ZONES` из `apps/standings/management/commands/setup_standing_zones.py`
   и не хранит собственной копии списка. Своей копии данных, мёртвых функций и
   неиспользуемых импортов в миграции нет — `ruff check` на файле чисто (кроме
   `RUF012 ClassVar` на `dependencies`/`operations`, это стандартный шум Django-миграций,
   которые исключены из baseline по CLAUDE.md). Проверено: чтение файла + grep
   `DEFAULT_ZONES` по репозиторию — 2 определения/использования, оба живые (команда
   определяет, миграция и команда используют в цикле).

2. **`config/pagination.py`.** Оба класса используются:
   `CreatedAtCursorPagination` — через строковую ссылку
   `DEFAULT_PAGINATION_CLASS = "config.pagination.CreatedAtCursorPagination"` в
   `config/settings/base.py` (это дефолт DRF, живой механизм загрузки по dotted-path,
   не мёртвый код несмотря на отсутствие прямого импорта класса).
   `KickoffCursorPagination` — прямой импорт и `pagination_class` в
   `apps/matches/views.py::MatchViewSet`.
   Прежнего `"rest_framework.pagination.CursorPagination"` в settings не осталось (грепнул
   по всему `backend/` — единственное упоминание в самом `config/pagination.py` как импорт
   базового класса, что ожидаемо).

3. **Сериализаторы.** Все перечисленные классы используются вьюхами, проверено grep +
   чтением файлов:
   - `StadiumSerializer` — вложен в `TeamSerializer` и `MatchDetailSerializer`.
   - `TeamShortSerializer` — вложен в `MatchListSerializer`, `MatchDetailSerializer`,
     `StandingSerializer`, `PlayerSerializer`.
   - `TeamSerializer` — `TeamViewSet.serializer_class`.
   - `PlayerSerializer` — `PlayerViewSet.serializer_class`, плюс явно в
     `TeamViewSet.squad`.
   - `MatchEventSerializer`, `LineupSlotSerializer` — вложены в `MatchDetailSerializer`.
   - `MatchListSerializer`/`MatchDetailSerializer` — переключаются в
     `MatchViewSet.get_serializer_class` по `self.action`.
   - `RoundSerializer` — `MatchViewSet.rounds`.
   - `StandingSerializer` — `StandingViewSet.serializer_class`.
   - `StandingZoneSerializer` — `config/api_views.py::ConfigView` (не вьюха-CRUD, но
     потребитель есть и это единственный по ТЗ канал зон в клиент, §2.2).
   - `PlayerSeasonStatsSerializer` — `PlayerViewSet.retrieve` (докладывается вручную в
     `season_stats` карточки игрока).
   `LocalizedNameSerializer` (удалённый) — grep по всему репозиторию (`*.py`, `*.yaml`,
   `*.md`) дал 0 совпадений: ни в коде, ни в перегенерированном `docs/openapi.yaml`
   следов не осталось.

4. **`localized_name` в `apps/models_base.py`.** Вызывается из двух мест:
   `LocalizedNameModel.name` (то же поведение, что было раньше, только вынесено в
   функцию) и `StandingZone.name` (`apps/standings/models.py`, не может наследовать
   `LocalizedNameModel` — Django запрещает переопределять поля абстрактного родителя,
   что и объясняет комментарий в коде). Дублирующей реализации резолва языка (второй
   копии словаря `{"kk":..., "ru":..., "en":...}` рядом) не осталось — grep
   `get_language()` показывает единственное место в `localized_name`.

5. **Поля без явного писателя/читателя** — раскладка «ждёт источника» vs «мёртво»:
   - `Team.logo_url` — писатель: `apps/ingest/mappers.py::upsert_team` (`dto.logo_url`),
     заполняется в `apps/providers/kff/parsers.py` (`team_from_center`,
     `team_from_overview`). Читатель: `TeamShortSerializer`, `TeamSerializer`. Полностью
     подключено в этом же этапе.
   - `Match.ticket_url`/`is_free_entry` — писатель: `mappers.py::upsert_match`
     (`dto.ticket_url`, `dto.is_free_entry`), парсер: `match_from_detail`. Читатель:
     `MatchDetailSerializer`. Полностью подключено.
   - `StandingZone.name_en` — заполняется явно в `DEFAULT_ZONES`
     (`setup_standing_zones.py`, все 4 зоны несут `name_en`) и отдаётся
     `StandingZoneSerializer`. Живое, не заглушка.
   - `Stadium.address`/`city_kk` — `address` пишет `mappers.py::upsert_stadium`
     (`dto.address`) и отдаёт `StadiumSerializer`. `city_kk` **не пишется мэппером**
     (в `upsert_stadium.fields` его нет), но поле и это поведение — не часть этого
     дифа: поле существует с недели 1 (`catalog/models.py`, вне диапазона
     `f8d7310..HEAD`), сам факт «источник не отдаёт казахский город» уже
     задокументирован для `Team.city_kk` в комментарии мэппера этапа 1. Не осиротело
     этим этапом — предсуществующий пробел данных, не код, оставленный без читателя;
     не включаю в «удалить», отмечаю здесь по прямому пункту задания.
   - `Player.name_en` — поле существует с недели 1, мэппер `upsert_player` его
     сознательно не пишет (казахские/английские имена не заполняются автоматически,
     см. комментарий у `name_kk` рядом). `PlayerSerializer` (новый в этом этапе) его
     отдаёт. Не новый мёртвый код: то же самое, что и `name_kk` — поле «ждёт ручного
     заполнения через админку» по явному решению этапа, не «никто не заполнит».

6. **Заготовки, которые должны были ожить.**
   - `PlayerSeasonStats` — отдаётся клиенту: `PlayerViewSet.retrieve` докладывает
     `season_stats` через `PlayerSeasonStatsSerializer`. Ожило.
   - `Standing.zone`/`form` — оба поля в `StandingSerializer.Meta.fields`. Ожило.
   - `Match.protocol_url` — в `MatchDetailSerializer.Meta.fields`. Ожило (само поле и
     писатель существовали раньше, но потребителя не было до этого этапа).
   - `MatchEvent.is_voided` — в `MatchEventSerializer.Meta.fields`, дополнительно
     используется в бизнес-логике `apps/ingest/aggregation.py:79` (агрегация статистики
     фильтрует отменённые события). Ожило.

7. **`.env.example` / management-команда / миграции — забытые переменные.**
   `QFL_CLUB_LOGOS_ENABLED` → `settings.QFL_CLUB_LOGOS_ENABLED` → читается
   `config/api_views.py::ConfigView.get`. `QFL_MIN_APP_VERSION` → там же. Оба имеют
   потребителя в этом же дифе. `QFL_SLOW_RESPONSE_SEC` в `.env.example` — это не новая
   переменная этапа 4: сама настройка (`config/settings/base.py`) и потребитель
   (`apps/providers/kff/client.py:251`) появились в этапе 3 (`f8d7310`); этап 4 только
   догнал `.env.example`, добавив туда документацию по уже живой переменной — не
   орфан.

## Осознанно оставлено

- `Stadium.city_kk` без писателя в мэппере — предсуществующий (W1) пробел данных
  источника, не относится к этому дифу; ждёт либо появления поля у источника, либо
  ручного заполнения через админку (по аналогии с `Team.city_kk`/`Player.name_kk`).
- `Player.name_kk`/`Player.name_en` без писателя в мэппере — сознательное решение
  этапа («казахские/английские имена не подменяются транслитерацией», см. комментарий
  в `apps/ingest/mappers.py::upsert_player`), поля ждут ручного заполнения через
  админку, а не автоматического источника.
- `DEFAULT_PAGINATION_CLASS` как dotted-string в settings — выглядит как «нет прямого
  импорта», но это штатный механизм DRF загрузки класса по пути; живой.
- `ZONES = DEFAULT_ZONES` в `0004_default_standing_zones.py` — лишний алиас, но не
  мёртвый код (используется в цикле ниже); не дотягивает до «удалить», это стилевая
  придирка вне области дифа dead-code.

## Под вопросом

Нет пунктов. Всё, что выглядело потенциально осиротевшим по пунктам задания, удалось
подтвердить как живое или как предсуществующий (вне дифа) пробел данных.

## Как проверял

- `git diff f8d7310` (весь диф этапа) + чтение всех untracked-файлов этапа
  (сериализаторы/вьюхи/пагинация/`config/api_views.py`/миграции/management-команда).
- `grep -rn` по `backend/` и `docs/` для: `LocalizedNameSerializer`,
  `rest_framework.pagination.CursorPagination`, `CreatedAtCursorPagination`,
  `KickoffCursorPagination`, `DEFAULT_ZONES`, `localized_name`, `QFL_SLOW_RESPONSE_SEC`,
  `env_bool`, `is_voided`, `protocol_url`, `PlayerSeasonStats`.
- `docker compose exec web ruff check` на всех новых/изменённых файлах этапа (пути
  относительно `/app` = `backend/`) — 0 ошибок неиспользуемых импортов/символов (кроме
  ожидаемого `RUF012` на миграции, исключённой из baseline).
- Сверка `docs/openapi.yaml`: раньше был `paths: {} / components: {}`, теперь полная
  схема со всеми путями `/api/v1/...` — согласуется с `make schema`, следов удалённого
  `LocalizedNameSerializer` в схеме нет.
