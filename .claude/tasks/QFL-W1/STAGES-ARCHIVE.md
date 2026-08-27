# QFL-W1 — полные записи закрытых этапов

## Этап 1: аудит данных kffleague.kz — done 2026-08-27

Дизайн-источник: — (нет визуала)
Что есть (из FEATURE-MAP): кода обращения к источнику нет; в образ уже поставлены
`httpx` и `selectolax` (`backend/requirements/base.txt`) — до аудита, то есть вслепую.
Что сделать:
- Разведка **до** написания парсера (ТЗ §5.2): `robots.txt`, затем `__NEXT_DATA__`
  и внутренние API-роуты Next.js. HTML-парсер — только если JSON недоступен.
- Проверить на **реальном сыгранном туре** наличие полей (ТЗ §5.4): минуты на поле
  каждого игрока, замены с минутами, ассисты, стартовые составы, автоголы,
  пенальти забитые и незабитые, сейвы.
- **Сверх §5.4 (решение kickoff 2026-08-27):** посещаемость матча (§3.5, публичная метрика лиги)
  и признак легионера у игрока (§3.3, влияет на ротацию и на выбор в фэнтези). Запросы те же,
  стоимость нулевая — итого в таблице 10 полей.
- Оформить `docs/data-audit.md`: таблица «поле — есть/нет/частично — где именно лежит
  (путь в JSON или селектор) — что это значит для правил начисления §4.2».
- Явный вывод по `ProviderCapabilities`: какие из `has_lineups / has_minutes_played /
  has_assists / has_saves / has_own_goals` будут `True` у `ScraperProvider`.
- Вывод по зависимостям: нужен ли `selectolax` вообще (если данные в JSON — снять).
Переиспользовать: хелперы `env*` (`backend/config/settings/base.py:11-27`) для
настроек источника; `QFL_DATA_PROVIDER` (`base.py:152`) не трогать.
Решения kickoff (2026-08-27):
- **robots.txt источника запрещает `/api/` и `/_next/`** — проверено запросом, `https://kffleague.kz/robots.txt`
  (`Disallow: /api/`, `Disallow: /_next/`, `Allow: /`, `Sitemap: https://kffleague.kz/sitemap.xml`).
  Это прямо противоречит подсказке §5.2 «или через внутренние API-роуты». Решение заказчика:
  **строго соблюдать robots.txt** — источником служат разрешённые HTML-страницы и встроенный
  в них `__NEXT_DATA__`, плюс `sitemap.xml` для поиска URL. `/api/` и `/_next/data/*.json`
  не используются даже для разведки.
- Следствие для риска: если в `__NEXT_DATA__` не окажется минут или ассистов, аудит вернёт
  «нет», и правила §4.2 придётся урезать — решение по ним принимает заказчик (гейт недели 4).
- Пробник остаётся в репо (`backend/scripts/probe_source.py`) как воспроизводимый: при редизайне
  сайта аудит повторяется, переписывать дороже. Сырые ответы — в gitignored-папку, в git не идут.
- Аудируется последний завершённый тур сезона-2026 (допущение, обратимо: тур задаётся аргументом).
Ограничения (ТЗ §5.2, авторизовано заказчиком 2026-08-27): не чаще 1 запроса
в 2 секунды, честный User-Agent, уважать `robots.txt`. Логотипы и фото не скачивать.
Критерии приёмки:
- WHEN открыт `docs/data-audit.md` THEN по каждому из 8 полей §5.4 стоит вердикт
  «есть / нет / частично» со ссылкой на конкретный путь в ответе источника
- WHEN источник отдаёт данные в JSON (`__NEXT_DATA__` или API-роут) THEN в документе
  зафиксировано, что HTML-парсер не пишется, и `selectolax` помечен к удалению
- WHEN хотя бы одно поле из «минуты» или «ассисты» отсутствует THEN в документе есть
  раздел «требует решения заказчика» с вариантами правки правил §4.2 — агент вариант
  не выбирает сам (ТЗ §5.4, §11)
- WHEN разведка выполнена THEN между запросами к источнику прошло ≥ 2 сек и это видно
  из кода/логов пробника
Пайплайн:
- [x] kickoff — sign-off 2026-08-27, решение по robots.txt зафиксировано
- [~] metrics-baseline  [skip: бэкенд-неделя, bundle-size нет; baseline lint/mypy/pytest = 0/0/2 в pipeline.config.md]
- [x] implement
- [~] дизайн-чекер     [skip: design_source none]
- [~] devtools-verify  [skip: UI нет]
- [x] pro-review — **Approve**: 0 critical, 0 major, 1 minor, 2 nit; все три починены и перепроверены
- [~] dead-code        [skip: нет признака — ничего не удалялось]
- [~] i18n-sweep       [skip: нет признака — пользовательского текста нет]
- [x] deps-audit — 0 добавленных зависимостей; 4 замечания по ранее добавленным, три отложены в финальные проверки  (признак был: решение по `selectolax`/`httpx`)
- [x] user-review — аудит показан заказчику 2026-08-27; три решения по нему открыты и ведутся
      как гейт недели 4, не как незакрытый пункт этапа
- [ ] commit — ждёт пользователя (обычный режим: индекс и коммит за ним)

### Отчёты чекеров
- `checks/stage-1-pro-review.md` — Approve, 0 critical, 0 major, 1 minor, 2 nit
- `checks/stage-1-deps-audit.md` — 0 добавленных зависимостей, 4 замечания по ранее добавленным


## Этап 2: модели справочной части — done 2026-08-27

### Этап 2: модели справочной части  [status: in-progress]  `logic-only`
Что есть (из FEATURE-MAP): восемь Django-приложений созданы, все `models.py` пустые;
миграций приложений нет; `makemigrations --check` в CI (`backend.yml:51`) уронит сборку
при модели без миграции.
Что сделать (ТЗ §6.2): `Tournament`, `Team`, `Player`, `Match`, `MatchEvent`, `Lineup`,
`MatchStat`, `Standing`, `PlayerSeasonStats`, `Device` — по своим приложениям
(`catalog`, `matches`, `standings`, `devices`).
- `external_ids: JSONField` с GIN-индексом у всех справочных моделей — переживание
  смены провайдера (§5.3).
- Локализация явными полями `name_kk / name_ru / name_en`, **не** `modeltranslation` (§6.1).
- `UniqueConstraint(MatchEvent: match, type, minute, player)` — дедупликация событий (§6.2).
- Статусы матча: `scheduled | live | halftime | finished | postponed | technical_defeat` (§2.1).
- Признак легионера у игрока (§3.3), посещаемость у матча (§3.5), цветовые зоны таблицы
  настройкой, а не хардкодом (§2.2).
- Модели фэнтези в этот этап НЕ входят — это неделя 4.
Решения kickoff (2026-08-27, по итогам аудита этапа 1):
- **`MatchEvent.player` — NOT NULL, резолв в `ingest/mappers.py` до сохранения.** Причина:
  `player_id` пуст у источника в 43% событий, а в Postgres `NULL != NULL` — констрейнт §6.2
  на таких записях дубликаты не задержит, и идемпотентность ingest (DoD недели 2) сломается
  молча. Неразрешённое событие = алерт, а не тихая запись. Сырые `source_player_number`
  и `team` всё равно храним — для разбора спорных начислений (§4.3, доверие к цифрам).
- **`name_kk` у игроков — nullable, фолбэк на русскую форму в сериализаторе.** Источник
  казахских имён не отдаёт (аудит §6). Пустое поле видно в админке — дозаполняется вручную.
  Критерий приёмки «`name_kk` заполнено обязательно» относится к клубам, где три языка есть.
- **`PlayerSeasonStats` создаём, `MatchStat` откладываем.** Сезонная статистика нужна для цен
  игроков (§4.1) и считается агрегацией из событий на W2. Пер-матчевой статистики источник
  не даёт вообще — таблица без данных и без потребителя появится вместе с `SotaProvider`.
- **`Stadium` — отдельная модель** (сверх §6.2). Источник отдаёт готовую сущность с `id`,
  `name`, `name_en`, `city`, `capacity`, `field_type`; §2.3 требует стадион у клуба, §3.5 —
  посещаемость, которую осмысленно сравнивать с вместимостью.
- Мапим сразу и то, что источник даёт сверх ТЗ: `referee`, `protocol_url`, `is_technical`,
  `half`, `live_phase`, `is_schedule_tentative`, `visitors`, `zone`, `form`, `position_change`,
  `formation`, `kit_color`, `field_position`, `is_captain`. Добавлять поля потом дороже.
Переиспользовать: раскладку приложений и `label` из `apps/<app>/apps.py`; новых
Django-приложений не создавать.
Критерии приёмки:
- WHEN выполнен `makemigrations --check --dry-run` THEN изменений не обнаружено
- WHEN применены миграции на чистой БД THEN `migrate` проходит без ошибок
- WHEN дважды сохранено одинаковое событие матча (match, type, minute, player) THEN БД
  отклоняет второе по `UniqueConstraint`
- WHEN у справочной модели запрошен `external_ids` THEN поиск по ключу использует
  GIN-индекс (виден в `EXPLAIN`)
- WHEN запрошено название клуба THEN доступны три поля `name_kk/name_ru/name_en`,
  и `name_kk` заполнено обязательно
- WHEN у игрока нет казахского имени THEN `name_kk` пуст, а не заполнен русской формой
  (расхождение видно в админке и поддаётся ручному дозаполнению)
- WHEN событие матча не резолвится в игрока по (клуб, номер) THEN оно не сохраняется молча,
  а поднимает ошибку
- WHEN прогнан `mypy .` THEN 0 ошибок (baseline не растёт)
Пайплайн:
- [ ] kickoff
- [ ] implement
- [ ] дизайн-чекер     [skip: design_source none]
- [ ] devtools-verify  [skip: UI нет]
- [ ] pro-review
- [ ] dead-code        [skip: нет признака]
- [ ] i18n-sweep       (признак есть: поля `name_kk/ru/en` — проверка полноты трёх локалей)
- [ ] deps-audit       [skip: манифест не тронут]
- [ ] user-review
- [ ] commit

### Отчёты чекеров
- `checks/stage-2-pro-review.md` — Approve with comments: 0 critical, 1 major, 1 minor, 1 nit
- `checks/stage-2-i18n-sweep.md` — жёстких находок нет, две заметки

### Пайплайн
- [x] kickoff — четыре решения по итогам аудита, sign-off 2026-08-27
- [x] implement — 11 моделей, 5 миграций, 13 тестов
- [~] дизайн-чекер [skip: design_source none] · [~] devtools-verify [skip: UI нет]
- [x] pro-review — Approve with comments; major (три потерянных поля) починен
- [~] dead-code [skip: нет признака — ничего не удалялось]
- [x] i18n-sweep — полнота локалей повторяет аудит §6, хардкода нет
- [~] deps-audit [skip: манифест не тронут]
- [x] user-review
- [ ] commit


## Этап 3: абстракция источника — done 2026-08-27

### Этап 3: абстракция источника — DataProvider  [status: in-progress]  `logic-only`
Что есть (из FEATURE-MAP): абстракции нет; `QFL_DATA_PROVIDER` (`base.py:152`) читается
настройками, но потребителя не имеет.
Что сделать (ТЗ §5.1):
- `apps/providers/base.py`: ABC `DataProvider` с шестью методами
  (`get_matches`, `get_match_details`, `get_standings`, `get_team`, `get_squad`,
  `get_player_stats`).
- DTO — обычные `dataclass` (`MatchDTO`, `MatchDetailsDTO`, `StandingDTO`, `TeamDTO`,
  `PlayerDTO`, `PlayerStatsDTO`), **не** модели Django.
- `ProviderCapabilities` с пятью флагами; значения для `ScraperProvider` берутся из
  вердикта этапа 1.
- Фабрика выбора провайдера по `QFL_DATA_PROVIDER` (`mock | scraper | sota`), неизвестное
  значение — громкая ошибка на старте, не тихий фолбэк.
- `apps/ingest/mappers.py`: граница DTO → модели; за неё специфика источника не проникает.
Решения kickoff (2026-08-27):
- **`MockProvider` — заготовка в этом этапе, фикстуры в этапе 4.** Критерий «фабрика возвращает
  MockProvider» иначе непроверяем, а граница этапов остаётся чистой.
- **`get_player_stats` у `ScraperProvider` поднимает `NotSupportedByProvider`.** Источник
  сезонной статистики не отдаёт (аудит §3); `PlayerSeasonStats` считается нашей агрегацией
  из событий на неделе 2. Провайдер — источник, а не вычислитель: иначе логика подсчёта
  расплывётся по каждой реализации провайдера.
- **Активация правил по возможностям — чистая функция `active_rule_codes(capabilities)`**
  плюс карта `rule_code → требуемая capability`, в `apps/providers/`. Тестируется без
  фэнтези-моделей; `ScoringRules` на неделе 4 её вызывает, а не дублирует.
- **`ScraperProvider` в этом этапе не пишется** (неделя 2 по §10) — только его
  `ProviderCapabilities` по вердикту аудита: `has_lineups=True`, `has_minutes_played=True`,
  `has_assists=True`, `has_saves=False`, `has_own_goals=False`.
- Решено без вопроса (обратимо): DTO — `dataclass(frozen=True, slots=True)` в
  `apps/providers/dto.py`; значение `QFL_DATA_PROVIDER` валидируется Django system check
  (падает на `manage.py check` и в CI, а не в рантайме у пользователя) и в самой фабрике;
  в маппер переезжает правило аудита «состав грузится до событий».
Переиспользовать: `QFL_DATA_PROVIDER` из настроек — своей переменной не вводить.
Критерии приёмки:
- WHEN `QFL_DATA_PROVIDER=mock` THEN фабрика возвращает `MockProvider`
- WHEN `QFL_DATA_PROVIDER` содержит неизвестное значение THEN приложение падает с
  понятным сообщением, а не работает на фолбэке
- WHEN провайдер объявляет `has_saves=False` THEN правило начисления за сейвы неактивно
  и это видно в возвращаемых правилах (§5.1)
- WHEN в DTO передана модель Django THEN mypy сообщает об ошибке типа (DTO строго dataclass)
- WHEN вызван любой метод `DataProvider` напрямую THEN поднимается `NotImplementedError`/ABC-ошибка
Пайплайн: как этап 2, i18n-sweep [skip: нет признака]

### Отчёты чекеров
- `checks/stage-3-pro-review.md` — Approve with comments: 0 critical, 2 major, 1 minor, 1 nit
- `checks/stage-3-dead-code.md` — 0 к удалению, 3 символа под вопросом

### Пайплайн
- [x] kickoff — четыре решения, sign-off 2026-08-27
- [x] implement — 8 модулей провайдеров + mappers.py, 27 тестов
- [~] дизайн-чекер / devtools-verify / i18n-sweep / deps-audit [skip: нет признака]
- [x] pro-review — Approve with comments; оба major починены с регрессионными тестами
- [x] dead-code — удалены `sync_squad` и `ProviderUnavailableError`
- [x] user-review
- [ ] commit
