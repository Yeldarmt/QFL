# QFL-W8 — этап 5 «Прайс-лист шире пяти полей» — pro-review

База: рабочее дерево vs `27579c5` (`git diff 27579c5` + untracked
`backend/apps/fantasy/price_list.py`, `backend/tests/test_fantasy_price_list.py`,
`mobile/lib/api/models/availability.dart`).

## Сводка по severity
- 🔴 Critical: 0
- 🟠 Major: 0
- 🟡 Minor: 0
- ⚪ Nit: 0

Замечаний нет.

## Что проверено
- Прочитаны целиком: `backend/apps/fantasy/price_list.py` (новый), `players.py`,
  `serializers.py`, `views.py` (изменённые), плюс непосредственные зависимости, которые
  `price_list.py` вызывает, но не меняет в этом этапе — `ownership.py`, `availability.py`
  (сверены на предмет числа запросов и семантики `None`/пусто).
- Диф `docs/openapi.yaml` — построчно (новая схема `Availability`, расширенная `PlayerPrice`,
  `injuries_supported` в `FantasySeries`, расширенный enum `sort`); совпадает с сериализаторами.
- Диф Dart-моделей (`player_price.dart`, `availability.dart`, `sort.dart`, `fantasy_series.dart`,
  `v1_client.dart`, `export.dart`) — сгенерированный код соответствует схеме, вручную не тронут.
- Диф `player_picker_sheet.dart` и всех задетых mobile-тестов/фикстур — сверено, что это
  вынужденное следствие расширения контракта (обязательные поля добавлены в JSON-фикстуры) и
  осознанное сужение UI-выбора сортировок до этапа 6 (задокументировано в коде), без лишнего.
- Тесты: `test_fantasy_price_list.py` (сборка строки, устойчивость сортировок, пустота vs
  ноль, статус без открытого тура) и добавленные тесты в `test_fantasy_players_api.py`
  (контракт эндпоинта, бюджет запросов, `injuries_supported`) — прочитаны целиком.
- Реально прогнано в контейнере `web`: `ruff check` + `ruff format --check` на изменённых
  backend-файлах — чисто; `mypy` на 4 изменённых файлах — `Success: no issues found`;
  `pytest tests/test_fantasy_price_list.py tests/test_fantasy_players_api.py` — 26 passed;
  полный `pytest` по репозиторию — весь набор зелёный (без регрессий на соседних тестах,
  задетых расширением контракта `FantasySeries`/`PlayerPrice`).
- Сверено с инвентарём предыдущих этапов: `series_points` и `form_average` — новые функции в
  `players.py`, не дублируют `points_by_player` (тур vs серия) и `player_form` (сырой
  спарклайн vs производное среднее); `PlayerSeasonStatsSerializer` переиспользован напрямую
  (не `many=True`), как и предписано решением kickoff 7 — N+1 не заведён.
- Разделение сортировки SQL/Python (критерий 1): цена и фамилия — во вьюхе, очки/форма/
  владение — в сервисе; тай-брейк по `PlayerPrice.pk` работает согласованно в обеих половинах
  и подтверждён тестом на инвертированном порядке входных строк.
- Смена `ListAPIView` → `APIView` и `ModelSerializer` → `Serializer` (критерий 2): пагинации у
  эндпоинта не было и раньше (`pagination_class = None` уже стоял), `AllowAny` сохранён и
  покрыт тестами без авторизации; `price`/`position` теперь `read_only` в схеме (были неявно
  read-only и в `ModelSerializer`-версии для ответа списком — расхождения нет).
- Бюджет запросов (критерий 3): `test_the_price_list_does_not_cost_a_query_per_row` реально
  прогнан и проходит с порогом 11 запросов на 1 и на 22 строки.

## Вердикт
**Approve.**
