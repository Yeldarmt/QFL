.DEFAULT_GOAL := help
COMPOSE := docker compose
BACKEND := $(COMPOSE) run --rm web
KIT_SOURCE ?= media/kits-source

# Прод-профиль (§7, неделя 13): свой compose-стек (`docker-compose.prod.yml` поверх
# `docker-compose.yml`) и свой `.env.prod` (в git не идёт, `.env.prod.example` — шаблон).
# `run --rm` без `web` в конце — команда добавляется в месте вызова (см. `deploy-migrate` и
# похожие), потому что боевой образ прод-профиля собран из `requirements/base.txt`, а не
# `dev.txt`, и внутри него нет ни pytest, ни ruff — только то, что нужно самому приложению.
PROD_COMPOSE := docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml
PROD_RUN := $(PROD_COMPOSE) run --rm

help: ## Список команд
	@grep -E '^[a-zA-Z0-9_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

up: ## Поднять окружение (web/worker/beat/postgres/redis)
	$(COMPOSE) up -d --build

down: ## Остановить окружение
	$(COMPOSE) down

logs: ## Логи web
	$(COMPOSE) logs -f web

migrate: ## Применить миграции (отдельный шаг деплоя, не старт контейнера)
	$(BACKEND) python manage.py migrate

makemigrations: ## Сгенерировать миграции
	$(BACKEND) python manage.py makemigrations

superuser: ## Создать администратора
	$(BACKEND) python manage.py createsuperuser

seed-mock: ## Загрузить фикстуры сезона-2026 (16 клубов, туры)
	$(BACKEND) python manage.py seed_mock

seed-mock-media: ## Нарисовать фото игроков для стенда (нужен QFL_MOCK_MEDIA_BASE_URL); дальше seed-mock
	$(BACKEND) python manage.py seed_mock_media

# Формы не рисуются, а раскладываются из готовых PNG: это настоящие рендеры заказчика.
# KIT_SOURCE — каталог ВНУТРИ backend/ (только он виден контейнеру), файлы названы
# идентификаторами источника. Конвертация рендеров в PNG с прозрачностью — TEST-PLAN.md.
seed-kit-images: ## Разложить формы клубов для стенда из готовых PNG (KIT_SOURCE=media/kits-source)
	$(BACKEND) python manage.py seed_team_kit_images --source $(KIT_SOURCE)

# Стенд фэнтези целиком, одной командой. Медиа НЕ трогается: фото, логотипы и формы собраны
# вручную и лежат вне git — `seed-mock-media` их затирает (грабля недели 10). Серия задаётся
# переменной: SERIES=2 make seed-stand.
#
# Два сыгранных тура, а не один (неделя 12): по одному туру не видно ни изменения места в
# таблице, ни движения по шкале уровней, а битве клубов нужен снимок болельщиков — его пишет
# `--freeze-fans` продуктовой заморозкой. Фазы раскладываются после туров: они группируют
# туры серии по месяцу дедлайна, то есть до `setup_fantasy_rounds` группировать нечего.
SERIES ?= 1
seed-stand: ## Разложить стенд фэнтези заново: календарь к «сейчас», цены, соперники, два сыгранных тура, болельщики, фазы, уровни
	$(BACKEND) python manage.py seed_mock --fresh
	$(BACKEND) python manage.py setup_fantasy_rounds $(SERIES)
	$(BACKEND) python manage.py seed_fantasy_prices $(SERIES)
	$(BACKEND) python manage.py seed_fantasy_rivals $(SERIES) --played-round 1 2 --scored-rounds 2 --freeze-fans
	$(BACKEND) python manage.py setup_fantasy_phases $(SERIES)
	$(BACKEND) python manage.py setup_fantasy_levels

# Стенд закрытого теста (нужны QFL_DATA_PROVIDER=replay и QFL_REPLAY_STAND=1): туры 1–2 заново
# под повтор. START — начало тура 1 по Алматы, SPEED — множитель скорости. Разложить заново после
# сухого прогона: REPLAY_ARGS=--restart. Старт тура 2 назначается в админке после трансферов.
SPEED ?= 6
replay-stand: ## Стенд закрытого теста: туры 1–2 под повтор (START=2026-10-10T15:00 SPEED=6)
	$(BACKEND) python manage.py setup_replay_stand --round-1-start $(or $(START),$(error Нужен START — начало тура 1, например START=2026-10-10T15:00)) --speed $(SPEED) $(REPLAY_ARGS)

replay-fast: ## Ускоренное расписание задач под повтор туров (только стенд закрытого теста)
	$(BACKEND) python manage.py setup_replay_schedule --fast

replay-normal: ## Вернуть штатное расписание задач
	$(BACKEND) python manage.py setup_replay_schedule --normal

schedule: ## Создать/обновить расписание задач ingest в БД (§6.4), идемпотентно
	$(BACKEND) python manage.py setup_ingest_schedule

zones: ## Создать/обновить цветовые зоны таблицы (§2.2), идемпотентно
	$(BACKEND) python manage.py setup_standing_zones

backfill: ## Загрузить все матчи сезона поштучно (~8 минут, 240 запросов к источнику)
	$(BACKEND) python manage.py backfill_season

ingest-once: ## Прогнать задачи ingest один раз вручную (без Celery)
	$(BACKEND) python -c "from apps.ingest import tasks; \
		print(tasks.sync_catalog()); print(tasks.sync_matches()); \
		print(tasks.sync_standings()); print(tasks.rebuild_player_stats())"

shell: ## Django shell
	$(BACKEND) python manage.py shell

lint: ## ruff check
	$(BACKEND) ruff check .

fmt: ## ruff format + автофиксы
	$(BACKEND) sh -c "ruff format . && ruff check --fix ."

type: ## mypy
	$(BACKEND) mypy .

test: ## pytest
	$(BACKEND) pytest

schema: ## Выгрузить OpenAPI-схему (источник правды контракта)
	$(COMPOSE) run --rm -T web python manage.py spectacular --validate > docs/openapi.yaml

# Схема сначала выгружается из сериализаторов, затем нормализуется под генератор
# (mobile/tool/normalize_openapi.dart объясняет, зачем), и только потом идёт в
# swagger_parser. docs/openapi.yaml при этом остаётся 3.1 — правка живёт в
# mobile/build/ и наружу не выходит.
gen-api: schema gen-api-only ## Выгрузить схему и перегенерировать Dart-клиент

# То же самое без похода в контейнер — для CI, где схема берётся из репозитория.
gen-l10n: ## Сгенерировать класс локализации из mobile/lib/l10n/arb/*.arb
	cd mobile && flutter gen-l10n

gen-api-only: ## Перегенерировать Dart-клиент из docs/openapi.yaml
	cd mobile && dart run tool/normalize_openapi.dart \
		../docs/openapi.yaml build/openapi.normalized.yaml
	cd mobile && dart run swagger_parser
	cd mobile && dart run build_runner build

landing-dev: ## Dev-сервер лендинга
	cd landing && yarn dev

# --- Прод (§7, неделя 13) --------------------------------------------------------------
# Разворачивается не агентом — на реальном VPS у него нет ни доступа, ни кредов (kickoff
# этапа 1). Цели ниже — рецепт для того, кто держит сервер, а не для CI.

deploy-build: ## Собрать боевые образы (requirements/base.txt, без dev-зависимостей)
	$(PROD_COMPOSE) build

deploy-up: ## Поднять боевой стек (postgres/redis/web/worker/beat/nginx/seaweedfs); миграции — отдельно
	$(PROD_COMPOSE) up -d

deploy-migrate: ## Применить миграции на бою — отдельным шагом, не при старте контейнера (§7)
	$(PROD_RUN) web python manage.py migrate

deploy-collectstatic: ## Собрать статику в общий с nginx том
	$(PROD_RUN) web python manage.py collectstatic --noinput

deploy-logs: ## Логи боевого web
	$(PROD_COMPOSE) logs -f web

deploy-down: ## Остановить боевой стек (данные в volumes сохраняются)
	$(PROD_COMPOSE) down

deploy-schedule: ## Завести расписание ingest (синхронизация с источником) и фэнтези (заморозка, пересчёт туров, напоминания) в БД
	$(PROD_RUN) web python manage.py setup_ingest_schedule
	$(PROD_RUN) web python manage.py setup_fantasy_schedule

deploy-backup-schedule: ## Завести расписание бэкапов в БД: дамп 04:00, проверка восстановления по воскресеньям, контроль свежести
	$(PROD_RUN) web python manage.py setup_backup_schedule

deploy-backup: ## Снять бэкап Postgres прямо сейчас (мимо расписания) и прогнать ротацию
	$(PROD_RUN) web python manage.py create_backup

deploy-backup-verify: ## Развернуть последний бэкап в отдельную базу и сверить с манифестом
	$(PROD_RUN) web python manage.py verify_backup

deploy-monitoring-schedule: ## Завести расписание мониторинга в БД: зонд задержки очереди (1 мин), сверка данных фэнтези (15 мин)
	$(PROD_RUN) web python manage.py setup_monitoring_schedule

deploy-cf-ips: ## Обновить диапазоны Cloudflare для realip nginx (закоммитить результат)
	deploy/nginx/update-cloudflare-ips.sh

.PHONY: help up down logs migrate makemigrations superuser seed-mock seed-mock-media seed-kit-images seed-stand replay-stand replay-fast replay-normal schedule zones backfill ingest-once shell lint fmt type test schema gen-api gen-api-only gen-l10n landing-dev deploy-build deploy-up deploy-migrate deploy-collectstatic deploy-schedule deploy-logs deploy-down deploy-backup-schedule deploy-backup deploy-backup-verify deploy-monitoring-schedule deploy-cf-ips
