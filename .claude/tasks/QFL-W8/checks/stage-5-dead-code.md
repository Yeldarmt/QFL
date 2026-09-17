# Dead-code — QFL-W8, этап 5 «Прайс-лист шире пяти полей»

База сравнения: рабочее дерево vs `27579c5` (диф этапа, ещё не закоммичен) + untracked
`backend/apps/fantasy/price_list.py`, `backend/tests/test_fantasy_price_list.py`,
`mobile/lib/api/models/availability.dart`.

## Итог: 0 удалить / 0 под вопросом на удаление (1 наблюдение без действия)

Смена базового класса вьюхи (`ListAPIView` → `APIView`) и сериализатора (`ModelSerializer` →
`Serializer`) не оставила сирот: все атрибуты/импорты, которые могли бы осиротеть, либо ушли
из дифа вместе со своим единственным потребителем, либо остались нужны другому коду того же
файла.

| # | Что | Где | Почему могло осиротеть | Как проверено | Вывод |
|---|-----|-----|------------------------|---------------|-------|
| 1 | `generics` (импорт) | `backend/apps/fantasy/views.py:14` | `PlayerPriceListView` перестал наследовать `generics.ListAPIView` | grep `generics\.` в файле — используется `LeagueStandingsView(generics.ListAPIView[FantasyTeam])` на `views.py:438`, не тронут этим этапом | не сирота |
| 2 | `StandingsLimitOffsetPagination` (импорт) | `backend/apps/fantasy/views.py:51` | `PlayerPriceListView.pagination_class` убран | grep — используется `LeagueStandingsView.pagination_class` на `views.py:443` | не сирота |
| 3 | `PlayerPrice` (импорт модели) | `backend/apps/fantasy/views.py:31` | `PlayerPriceSerializer` теперь над `PriceRow`, не над моделью | grep в файле — `_prices()` (`views.py:181,183`) продолжает строить `QuerySet[PlayerPrice]` из ORM, это источник строк для `price_list.rows()` | не сирота |
| 4 | `PlayerPrice` (импорт модели) | `backend/apps/fantasy/serializers.py` | `PlayerPriceSerializer` переведён на dataclass `PriceRow` | диф убрал именно этот импорт из `serializers.py` (был в списке моделей, теперь его нет); grep по файлу после правки — 0 упоминаний `PlayerPrice` в `serializers.py` | уже убран автором этапа корректно, не оставлено |
| 5 | `points_by_player` | `backend/apps/fantasy/players.py:17` | добавление соседних `series_points`/`form_average` могло вытеснить старую функцию | `git grep points_by_player` по всему репо на базовом `27579c5` (до дифа этапа 5) — уже тогда единственные вызовы были в `backend/tests/test_fantasy_player_points.py`, продакшен-вызывающего не было и до этого этапа (функция появилась этапом 3, коммит `9de57c6`, без потребителя). Этот диф её не трогает | **не в скоупе**: сирота (если это сирота) не этого дифа — пре-существующее с этапа 3, не удалять здесь |
| 6 | `form_rounds` | `backend/apps/fantasy/players.py:73` | могла быть вытеснена новым `series_points` | grep — вызывается из `player_form()` (`players.py:100`), который вызывается из `price_list.rows()` (`price_list.py:69`) | не сирота, живая цепочка |
| 7 | `Sort.$valuesDefined` | `mobile/lib/api/models/sort.dart:50` (генерируемый файл) | `player_picker_sheet.dart` заменил `for (final option in Sort.$valuesDefined)` на `for (final option in _offered)` — диф убрал единственный вызов | `git grep "Sort.\$valuesDefined" 27579c5` — до дифа был ровно один вызов, этим дифом удалён; после дифа `grep -rn "Sort.\$valuesDefined"` по `mobile/lib` и `mobile/test` — 0 вхождений. НО: тот же геттер `$valuesDefined` сгенерирован для 11 из 12 других enum-моделей (`position.dart`, `status.dart`, `language_enum.dart`, `field_type_enum.dart`, `event_type_enum.dart`, `fantasy_round_status_enum.dart`, `league_kind_enum.dart`, `platform_enum.dart`, `tournament_kind_enum.dart`, `status_enum.dart`, `fantasy_series_status_enum.dart`) и там тоже 0 вызовов — это стандартный неиспользуемый бойлерплейт генератора `make gen-api`, а не последствие именно этого дифа | **осознанно оставлено** (см. ниже) — не файл на удаление: это часть шаблона кодогенерации, трогать вручную бессмысленно (перегенерируется), удалять из генератора — вне рамок этапа |

## Под вопросом
Пусто — по всем найденным кандидатам подтверждение (grep по монорепо + сверка с состоянием
до дифа) доведено до конца.

## Осознанно оставлено
- **`Sort.$valuesDefined` в `mobile/lib/api/models/sort.dart`** — потерял единственный
  call-site этим дифом, но это сгенерированный геттер (`// GENERATED CODE - DO NOT MODIFY BY
  HAND`), который и без этой правки не используется в 11 из 12 остальных enum-моделей
  Dart-клиента (`make gen-api` штампует его для каждого enum единообразно). Ручное удаление
  бессмысленно — вернётся при следующей генерации; вопрос к генератору/шаблону, а не к
  этому этапу.
- **Новые поля `PlayerPrice` / `PriceRow` без потребителя в UI** — `season_stats`, `points`,
  `form`, `form_average`, `ownership`, `availability` (Dart-модель `player_price.dart`) и
  `injuries_supported` (`fantasy_series.dart`), а также шесть новых значений `Sort`
  (`points`, `-points`, `form`, `-form`, `ownership`, `-ownership`) — часть контракта,
  сгенерированного в этом же коммите (`make schema` + `make gen-api`), но в мобильном UI не
  отрисовываются: это зафиксировано в `.claude/tasks/QFL-W8/STAGES.md` (этап 5, «Решения
  kickoff», п.5 и запись в журнале 2026-09-16) как перенос на этап 6 («Карточка игрока в шите
  выбора»). `_SortFilter` в `player_picker_sheet.dart` сузил предложение до
  `_offered = [Sort.minusPrice, Sort.price, Sort.name]` намеренно — по той же причине
  (нет полей в строке, чтобы показать результат сортировки). Не дублировать — не мёртвый
  код, а контракт, ожидающий потребителя следующим этапом.
- **Два переписанных комментария** (docstring `PlayerPriceSerializer` в
  `backend/apps/fantasy/serializers.py` и `PRICE_LIST_SORTS` в `backend/apps/fantasy/views.py`)
  и аналогичный докстринг Dart-модели `player_price.dart` — не орфографический мусор, а
  запланированное решение kickoff'а этапа 5 (п.5): обосновывали отсутствие того, что этот
  этап добавил, и правка уже сделана автором этапа в этом же дифе.
- **Тест `points_is_not_a_sort`** (`backend/tests/test_fantasy_players_api.py`) удалён
  диффом сознательно и заменён на `sort_is_a_field_not_an_order` (`sort=form_average`):
  `sort=points` стал легальным значением этого же этапа, старый тест проверял
  опровергнутое поведение — не сирота, корректное удаление автором этапа.
- **`points_by_player` (`backend/apps/fantasy/players.py:17`)** — без продакшен-вызывающего,
  но это состояние существует с этапа 3 (коммит `9de57c6`), диф этапа 5 её не касается.
  Вне рамок этого чек-прохода (см. таблицу, п.5); если репозиторий хочет это почистить —
  отдельный пункт для dead-code по всей ветке/задаче, не для этапа 5.

## Что смотрел (для полноты, без находок)
- `docs/openapi.yaml` — диф ограничен добавленными полями/enum-значениями и двумя
  целенаправленными фиксами (`position` вернул `$ref` на `PositionEnum`, описание пути —
  докстрока класса), ничего не удалено бесследно.
- `mobile/lib/api/export.dart` — новый экспорт `models/availability.dart` подключён,
  барrel не оставляет висячих реэкспортов.
- `mobile/test/support/fixtures.dart` (`emptyPriceShowcase`) — используется в 3 тестовых
  файлах (`player_pick_test.dart`, `transfers_and_chips_test.dart`, `share_flow_test.dart`),
  не сирота.
- Остальные тронутые mobile-тесты (`squad_assembly_test.dart`, `share_cards_test.dart`,
  `points_screen_test.dart`, `leagues_test.dart`) — только аддитивные правки под новые
  обязательные поля фикстур, ничего не удалено.
- `backend/apps/fantasy/price_list.py`, `backend/tests/test_fantasy_price_list.py` — новые
  файлы, осиротеть не могут по определению области чек-прохода.
