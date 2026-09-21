# Dead code — QFL-W9, этап 2 «Фото игрока в контракте»

База сравнения: `git diff 80c43c0...` (рабочее дерево, включая untracked
`backend/apps/catalog/migrations/0006_player_photo_urls.py`).

## Результат: 0 удалить / 0 под вопросом

Диф этапа — только добавления (модель, DTO, парсер, сериализаторы, `/config/`, миграция,
Dart-модели, тесты, фикстуры). Ни одного удалённого или заменённого символа/поля в дифе
нет, поэтому сирот в узком смысле («что осиротело из-за ЭТОГО дифа») не образовалось.

Особо целевая проверка по наводке — «не остался ли где-то `photo_url_large` в
`PlayerShort`/`matchPlayer`, раз его убрали из короткого игрока после первой генерации
клиента»: подтверждено, что убирать было неоткуда — в текущем дифе `PlayerShort`/
`PlayerShortSerializer`/`matchPlayer()` получили только `photo_url_avatar`
(`PhotoAvatarUrlMixin`), `photo_url_large` им не добавлялся ни на одном шаге этого дифа.
Явных orphan-ссылок не найдено.

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| — | — | — | — | — | — |

Пусто — находок нет.

## Под вопросом
Нет пунктов.

## Осознанно оставлено
- `photoUrlAvatar` / `photoUrlLarge` в сгенерированных Dart-моделях (`player.dart`,
  `player_with_season_stats.dart`) и `photoUrlAvatar` в `player_short.dart` пока не читает
  ни один виджет — `grep -rln "photoUrlAvatar\|photoUrlLarge" mobile/lib/` находит только
  сгенерированные модельные файлы (`*.dart`, `*.g.dart`, `*.freezed.dart`), ни одного
  файла в `mobile/lib/features/`. Это ожидаемо: этап 2 — контракт (backend + сгенерированный
  клиент), отрисовка силуэта/фото — по чеклисту недели отдельный последующий этап; поля не
  осиротели, они рождены для потребителя, который появится позже.
- `PhotoAvatarUrlMixin` / `PhotoUrlMixin` в `backend/apps/catalog/serializers.py` — оба
  использованы (`PlayerShortSerializer` и `PlayerSerializer` соответственно), проверено
  прямым grep по файлу — не мёртвый код, это и есть новый публичный контракт `/api/v1/`.
- Параметры `photoUrlLarge`/`photoUrlAvatar` в фикстур-хелперах `player()` и
  `matchPlayer()` (`mobile/test/support/fixtures.dart`) почти везде вызываются с дефолтным
  `''`, но сами хелперы живые: `fixtures.player(...)` вызывается из
  `mobile/test/features/catalog/{team_screen_test.dart,player_screen_test.dart}`,
  `mobile/test/features/standings/standings_screen_test.dart` — параметр участвует в
  собираемой JSON-карте, которую реально проверяют тесты Player-модели; не дублирующий
  мёртвый путь, а штатный опциональный аргумент.

## Что смотрел
- Полный диф файлов этапа (`models.py`, `serializers.py`, `dto.py`, `parsers.py`,
  `mappers.py`, `api_views.py`, `settings/base.py`, `.env.example`, миграция,
  `docs/openapi.yaml`, все Dart-модели и все изменённые mobile-тесты/фикстуры) против
  `80c43c0`.
- Целевой grep по монорепо: `photo_url_large`, `photoUrlLarge`, `photo_url_leaderboard` —
  все найденные упоминания живые и парные (backend модель/сериализатор/тест ↔ Dart-модель/
  фикстура), ни одного «висящего» после удаления.
- Проверено, что `LineupSlotDTO` (заявка матча) намеренно не получил полей фото — так и
  задокументировано в `test_ingest_mappers.py`, соответствует `dto.py`.
- Проверено потребление новых Dart-полей в `mobile/lib/` (UI) — пока не подключено ни одним
  виджетом; отнесено к «осознанно оставлено», не к сиротам, так как поля не теряли
  потребителя, а ещё не получили его (следующий этап по чеклисту недели).
