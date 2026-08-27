.DEFAULT_GOAL := help
COMPOSE := docker compose
BACKEND := $(COMPOSE) run --rm web

help: ## Список команд
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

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

gen-api: schema ## Перегенерировать Dart-клиент из OpenAPI (появится на неделе 3)
	@echo "TODO(неделя 3): генерация Dart-клиента из docs/openapi.yaml"

landing-dev: ## Dev-сервер лендинга
	cd landing && yarn dev

.PHONY: help up down logs migrate makemigrations superuser seed-mock shell lint fmt type test schema gen-api landing-dev
