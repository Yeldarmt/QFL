# i18n-sweep — QFL-W5, этап 4 «Эндпоинты фэнтези»

База сравнения: `git diff 23126d9 -- backend/` (изменённые файлы: `serializers.py`, `urls.py`,
`views.py`, `config/query_params.py`, `tests/conftest.py`) **плюс** `apps/fantasy/teams.py` —
новый файл, отсутствующий в дифе, потому что он ещё не в индексе (`git status` → `??`), но
импортируется новым кодом `views.py` (`team_services.*`) и целиком относится к этому этапу.
Смотрел его так же внимательно, как отслеженные файлы.

Механизм проекта (`.claude/pipeline.config.md#i18n` + `config/exceptions.py`): backend не
переводит текст сам. Отказ — конверт `{code, detail, fields}`: `code` машинный (по нему клиент
выбирает подпись из `mobile/lib/l10n/`), `detail` русский и предназначен только для
админки/логов/Sentry — пользователю не показывается (задокументировано в докстроке
`DomainError`/`API_ERROR`). Локализация справочных сущностей — явные поля
`name_kk/name_ru/name_en`, коллации по языку запроса через `models_base.py`. Никаких
`get_*_display()` наружу. Использовал уже принятую в стадиях 1–3 методологию (см.
`checks/stage-1-i18n-sweep.md`, `checks/stage-3-i18n-sweep.md`) — не переоткрывал то, что там
уже подтверждено, а сверял диф этапа с тем реестром.

## Находки

Пусто по всем шести классам методологии (хардкод / неполная локаль / динамический ключ /
формат без локали / склейка / плюрализация). Ниже — что именно проверено и почему не найдено.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|---------------------------|
| — | нет находок | — | — | — |

## Проверено по пунктам задания

**1. Машинский код у каждого нового отказа.** Все новые `raise` в `views.py`/`teams.py`
проходят через `DomainError`/DRF-исключения с явным `code=` (или через `default_code`
класса) — см. полный список кодов ниже. Пустого/только-русского отказа не нашёл.

**2. Пользовательский текст без кода мимо конверта.** Не нашёл. Единственные строки во
вьюхах и сериализаторах — (а) `detail` доменных исключений (русский, документированно
admin/log-only, не флагуется по методологии), (б) `help_text`/`description` в
`extend_schema`/`OpenApiParameter` — это Swagger-документация для разработчика, не тело
ответа. `get_*_display()` не вызван нигде в дифе (проверил `grep` по `serializers.py`,
`views.py`) — коды enum (`Chip.choices`, `Player.Position.values`, `position`) уходят как
есть, подпись собирает клиент.

**3. Полнота трёх языков во вложенных сериализаторах новых сущностей.**
- `PlayerPriceSerializer` → `club = TeamShortSerializer` — полный (`name/name_kk/name_ru/
  name_en`), сверено с `apps/catalog/serializers.py:89-100`.
- `PlayerPriceSerializer`/`SquadPlayerSerializer`/`PointsEntrySerializer` → `player =
  PlayerShortSerializer` — поля `name/name_kk/name_en`, явного `name_ru` нет. Это НЕ находка
  этапа: `Player` не имеет поля `name_ru` вовсе (`catalog/models.py:94-97`), русская форма —
  `full_name`, и `PlayerNameMixin.get_name()` (`catalog/serializers.py:147-151`) уже фолбэчит
  `name_kk → full_name → name_en` явным комментарием «у игрока нет поля `name_ru`». Решение
  задокументировано в week 3 (DESIGN-QUESTIONS 2026-08-29) и `PlayerShortSerializer` не
  менялся этим этапом — просто переиспользован новыми сериализаторами фэнтези тем же
  способом, что и в `matches/serializers.py`. Фолбэк-стратегия проверена — находкой не
  считаю, вынес в «осознанно не переводится».
- `TeamRefSerializer` (новый, `FantasyTeam`) → поля `("id", "name")`, без `name_kk/ru/en`.
  Тоже не находка: `FantasyTeam.name` — не справочная сущность, а имя, придуманное самим
  пользователем при создании команды (`FantasyTeam.name = models.CharField(max_length=64)`,
  `teams.py:create_team`), локализовать нечего — это не то же самое, что `name` клуба
  `catalog.Team`. Правило «три языка в каждом ответе справочных сущностей» на
  пользовательский ввод не распространяется.
- `MyTeamSerializer.round` / `RoundPointsSerializer.round` → `FantasyRoundShortSerializer`
  (`id, round, deadline_at, status`) — у тура нет текстового названия вовсе, локализовать
  нечего, `status` — код enum.

**4. Сортировка/форматирование по языку — общий механизм, не своя копия.**
`PlayerPriceListView._ordering` (`views.py`, `sort=name`) использует
`NAME_COLLATIONS[localized_name_field()]` и `Collate(...)` из `apps/models_base.py` — тот же
словарь коллаций и та же функция выбора языка запроса, что и у справочника (`localized_name_
order`). Копии коллаций не заведено. Сортировка идёт по `last_name`/`first_name`, а не по
`name`-полю — задокументированное отклонение (`name_kk` игрока почти всегда пуст,
docs/data-audit.md §6), собственного языкового переключателя не изобретает, только выбирает,
какое физическое поле коллировать. `decimal_param`/`choice_param`/`int_param`
(`config/query_params.py`) — параметры фильтра, не пользовательская копия, локали не требуют;
`InvalidParameterError.default_code = "invalid_parameter"` уже учтён в долге этапа 1, новый
`decimal_param` просто ещё одна точка вызова того же кода.

## Новые машинные коды отказа этапа 4 (долг ARB недели 6)

Сверил с уже залогированными кодами (`STAGES.md` → «Ожидают подтверждения пользователя»:
этап 1 — `round_locked, formation_invalid, chip_unavailable, chip_spent, fantasy_error,
invalid_parameter, series_not_started` + сквозные DRF; этап 2 — восемь кодов состава/лимитов;
этап 3 — семь кодов аккаунтов). Эндпоинты этапа 4 действительно способны довести до клиента
ещё и `round_locked` (`views.py:open_round`), `chip_unavailable`/`chip_spent`
(`MyTeamChipView` → `transfers.play_chip/cancel_chip`), `formation_invalid` и все восемь
кодов состава/лимитов (`MyTeamSquadView` → `lineup.set_squad`) — но эти коды УЖЕ в долге
предыдущих этапов, только теперь стали физически достижимы через HTTP; повторно не
перечисляю.

Действительно новых кодов, не встречавшихся в реестре раньше, четыре:

1. **`team_not_found`** — `backend/apps/fantasy/views.py:71` (`own_team()`: у пользователя
   ещё нет команды в активной серии — 404 на любом пути `/my-team/*`) и
   `backend/apps/fantasy/views.py:339` (`RoundPointsView._requested_team`: запрошена чужая
   команда, которой в серии нет). Один код на два разных по механике случая — оба
   действительно «команда не найдена», подпись может быть общей.
2. **`squad_hidden`** — `backend/apps/fantasy/views.py:343` (`RoundPointsView.
   _requested_team`, `PermissionDenied`): чужой состав скрыт до дедлайна тура.
3. **`round_not_found`** — `backend/apps/fantasy/views.py:350` (`_round_by_number`): в серии
   нет тура с таким номером.
4. **`team_exists`** — `backend/apps/fantasy/teams.py:34` (`TeamExistsError`, `default_code`):
   повторный `POST /my-team/` при уже существующей команде в серии.

Без подписей на эти четыре кода клиент недели 6 покажет пустую строку на: первом входе в
«Моя команда» без заведённой команды, повторном тапе «создать команду», попытке посмотреть
расшифровку чужого тура до дедлайна и запросе несуществующего тура. Не блокирует неделю 5
(экранов фэнтези ещё нет), но обязано попасть в список W6 вместе с долгом этапов 1–3.

## Сводка по языкам

Backend не ведёт свой ARB-словарь — сверять расхождения kk/ru/en по ключам не для чего на
этом уровне. Локализация данных этапа: у сущностей, которые сериализаторы этого этапа
добавили в ответ, ровно один справочный объект с текстовым названием — `club` (`catalog.Team`
через `TeamShortSerializer`) — и он несёт все три поля синхронно, расхождений нет
(модель `LocalizedNameModel` заполняет все три поля одной операцией, частичного добавления
языка в этом дифе не было). `FantasyTeam.name` и `Player.name_ru`(отсутствующий) — не
относятся к трёхъязычному контракту по причинам из пункта 3 выше.

## Осознанно не переводится

- `ApiError.detail` во всех новых отказах (`views.py`, `teams.py`) — русский текст для
  админки/логов/Sentry, пользователю не показывается по дизайну; клиент читает только
  `code`. Задокументировано в `config/exceptions.py` (без изменений этим этапом).
- `PlayerShortSerializer` без явного поля `name_ru` — у `Player` такого поля в модели нет,
  русская форма — `full_name`, фолбэк на неё уже реализован в `PlayerNameMixin` (week 3,
  вне этого дифа). Новые сериализаторы фэнтези (`PlayerPriceSerializer`,
  `SquadPlayerSerializer`, `PointsEntrySerializer`) лишь переиспользуют существующий
  сериализатор без изменений.
- `TeamRefSerializer.name` (`FantasyTeam`) — имя команды, которое ввёл пользователь при
  создании; не справочная сущность, трёхъязычность к нему неприменима.
- `help_text`/`OpenApiParameter.description` в `extend_schema` (`views.py`) — документация
  Swagger/схемы для разработчика, не элемент тела ответа.
- Docstring-обоснования в коде (например, объяснение выбора `PUT` для записи состава) —
  внутренние комментарии, не копия интерфейса.
