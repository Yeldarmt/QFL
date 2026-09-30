# QFL-W13 — pro-review, этап 1 (VPS и прод-топология контейнеров)

База сравнения: `git diff main` (uncommitted) + untracked-файлы этапа. Проектного скилла
`.claude/skills/pro-review/` в репо нет — ревью по CLAUDE.md (§11, конвенции) + senior best
practices. `pipeline.config.md` подтверждает: логика начисления очков в этом дифе не
затрагивается (backend/DevOps-этап, logic-only).

## Сводка
- 🔴 critical: 0
- 🟠 major: 0
- 🟡 minor: 1
- ⚪ nit: 1

## Находки

- 🟡 minor — `Makefile:122` (`deploy-up: ## Поднять боевой стек (postgres/redis/web/worker/beat/nginx/minio)`) — забытое упоминание `minio` ровно там, где по смыслу задачи требуется проверить его отсутствие (адверсарпункт §1 задания): реальный сервис в `docker-compose.prod.yml` называется `seaweedfs`, а не `minio` (решение implement — minio недоступен). Подтверждено grep'ом по всему репо: единственное "забытое" упоминание вне объяснительных комментариев про смену решения — везде остальные (base.py, prod.py, requirements/base.txt, docker-compose.prod.yml, deploy/README.md, .env.prod.example) корректно говорят "SeaweedFS, не minio". Фикс: заменить в help-строке `minio` на `seaweedfs` (или обобщить до "файловое хранилище"), чтобы `make help` не вводил оператора в заблуждение при поиске контейнера по имени.

- ⚪ nit — окно между `make deploy-up` и `make deploy-collectstatic` (README, «Первый разворот»): `STORAGES["staticfiles"]` = `ManifestStaticFilesStorage` требует `staticfiles.json`, которого до первого `collectstatic` нет; в это окно `nginx`+`web` уже слушают порт 80, и любой запрос к `/admin/` (django.contrib.admin в `INSTALLED_APPS`, использует `{% static %}` в своих шаблонах) отдаст 500, а не 404/redirect. drf-spectacular Swagger UI не задет (sidecar-пакет не подключён — CDN, не локальная статика), так что риск ограничен `/admin/`. Не блокер (первый деплой без реального трафика, порядок команд в README явно последовательный и уже уводит от этого), но стоит либо явно упомянуть в README «не пускать пользователей на /admin/ до collectstatic», либо (на будущее) склеить `deploy-up`+`deploy-collectstatic` для первого разворота.

## Проверено адверсариально (по пунктам задания)
1. **minio → SeaweedFS последовательность**: grep `-i minio` по всему репо — везде вне пояснительных комментариев о смене решения корректно; единственное реальное забытое упоминание — `Makefile:122` (см. finding выше).
2. **`!override` на `env_file`/`volumes`/`ports`**: прочитан `docker-compose.prod.yml` целиком построчно вместе с базовым `docker-compose.yml`. `postgres` (`volumes`+`ports`), `redis` (`ports`), `web`/`worker`/`beat` (`env_file`+`volumes`, `ports` не нужен — в базовом файле у worker/beat портов и не было) — везде, где в базовом файле есть списковое поле, тег стоит. Дыр не найдено.
2a. **Отдельные образы/тома**: `web`/`worker`/`beat` — свои `image:` (`qfl-web-prod`/`qfl-worker-prod`/`qfl-beat-prod`), `postgres` — свой volume `pgdata_prod`. `redis` не имеет volume ни в dev, ни в prod (эфемерный и там, и там) — дублировать нечего, коллизии нет. Общий `name: qfl` в обоих профилях — намеренно (это override-механизм compose, не два независимых стека); журнал сам документирует, что это ограничивает одновременный локальный запуск обоих профилей, и это принято как приемлемое (на VPS прод — единственный профиль). Не новая находка, а подтверждение уже сделанного анализа.
3. **`refuse_missing_media_storage` + `STORAGES`**: прочитан код `guards.py` — проверяет все четыре переменные разом (`if not (endpoint_url and access_key and secret_key and bucket)`), вызывается в `prod.py` до определения `STORAGES`, оба ключа (`default`/`staticfiles`) осмыслены. Риск `ManifestStaticFilesStorage` на первом деплое реален, но низкий и почти закрыт документированным порядком команд — см. nit выше.
4. **Тесты SMS/push**: оба `test_production_starts_with_*` теперь выставляют и SMS, и push, и все 4 медиа-переменные — не потому что гейты медиа "обойдены", а потому что `prod.py` вызывает гварды последовательно (SMS → push → media) и любой тест, который должен дойти до конца модуля, обязан пройти все предыдущие. `test_production_does_not_start_with_the_console_channel`/`_console_provider` НЕ выставляют медиа-переменные и по-прежнему падают на своём (более раннем) гварде — порядок вызовов в `prod.py` это гарантирует, проверено чтением файла, не предположено. Новый параметризованный тест `test_production_does_not_start_without_media_storage_credentials` бьёт по каждой из 4 переменных отдельно. Ослабления существующих проверок не найдено.
5. **`nginx.conf`**: `proxy_pass http://web:8000`, `proxy_set_header Host/X-Real-IP/X-Forwarded-For/X-Forwarded-Proto` — корректно, `X-Forwarded-Proto: $scheme` честно шлёт "http" (TLS ещё не подключен, этап 2) — согласовано с `SECURE_SSL_REDIRECT=True` в `prod.py` (ожидаемый 301). `QFL_NUM_PROXIES=1` в `.env.prod.example` соответствует `NUM_PROXIES` в DRF-throttling (`base.py:166`) — ровно один прокси (nginx) перед приложением, комментарии в обоих файлах согласованы.
6. **`Makefile` `deploy-*`**: `PROD_COMPOSE`/`PROD_RUN` синтаксически корректны, `deploy-migrate`/`deploy-collectstatic` собираются в `web python manage.py ...` без опечаток, `.PHONY` обновлён на все 6 новых целей. Единственная опечатка — не в самой команде, а в help-тексте (см. finding 1).

## Что не проверено (вне охвата чекера / логического дедупа)
- Реальный запуск на VPS — `[live: user-side]` по решению kickoff, агенту недоступно.
- `ruff`/`mypy`/`pytest` не перезапускались этим чекером — цифры (0/0/1079 passed) взяты из журнала implement (STAGES.md), не воспроизведены заново.
- `dead-code`/`i18n-sweep` — skip по признаку (задокументировано в STAGES.md, согласен: этап не удаляет код и не добавляет пользовательский текст).
- `deps-audit` (django-storages/boto3) — отдельный обязательный чекер по плану этапа, не дублирую здесь.

## Вердикт
**Approve with comments** — один подтверждённый minor (забытое "minio" в help-тексте `Makefile`) и один nit (окно `/admin/` до `collectstatic`). Ни один не блокирует мердж этапа; рекомендую поправить minor в этом же проходе (одна строка), nit — на усмотрение.
