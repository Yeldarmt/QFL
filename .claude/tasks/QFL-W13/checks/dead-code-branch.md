# dead-code — вся ветка QFL-W13 (86184c5..HEAD)

Тул `unused_code` в конфиге не объявлен (vulture не установлен) — грепом по backend/, deploy/, compose, Makefile, .env*.

Итог: 0 удалить / 1 под вопросом.

## Находки к удалению
Нет.

## Под вопросом
| # | Что | Где | Почему | Что не подтверждено |
|---|-----|-----|--------|---------------------|
| 1 | Цепочка медиа-хранилища без потребителя: `django-storages`, `QFL_MEDIA_S3_*`, `STORAGES["default"]`, `refuse_missing_media_storage`, bucket `qfl-media` | backend/requirements/base.txt:19-27, backend/config/settings/base.py:238-253, backend/config/settings/prod.py:26-28,47-67, backend/config/settings/guards.py:55-76 | Ни одного `FileField`/`ImageField`/`default_storage` в backend (grep по *.py). Написано по прямому требованию §7 «заранее» (комментарий base.py:243-252) — вызвано не диффом, а скоупом тикета, не сиротство | Решение владельца: держать до первой загрузки или вынести. Гард при этом блокирует старт прода без ключей хранилища, которым никто не пользуется (но SeaweedFS нужен и бэкапам) |

## Осознанно оставлено
- Константы/типы `apps/monitoring/independent_scoring.py` (FULL_TIME, TYPE_*, RULE_*, `conceded_by`, `played_to`, `time_on_pitch` и др.): вынос из `scripts/verify_fantasy_round.py`; в скрипте старые определения удалены, импорты скрипта (verify_fantasy_round.py:44-62) и `fantasy_audit.py` покрывают публичные символы; приватные — внутри модуля используются (grep -w, >=2 вхождения).
- `scripts/verify_fantasy_round.py` — ручной скрипт (`python -m`), ссылок из Makefile нет, это штатно; пост-диф сирот в нём нет (ruff F401 в CI).
- Все настройки QFL_BACKUP_* (KEEP_DAILY/WEEKLY, STALE_HOURS, RESTORE_DB, S3_*) — читаются в apps/backups/services.py и storage.py, тесты есть. QFL_QUEUE_LAG_* — apps/monitoring/queue.py:36-75.
- QFL_QUEUE_LAG_* и QFL_BACKUP_KEEP/STALE/RESTORE_DB есть в settings, но не в `.env.prod.example` — это не сироты, а необязательные оверрайды с дефолтами (QUEUE_LAG — в `.env.example:74-75`, описан в deploy/README.md).
- Все 11 целей Makefile `deploy-*` в .PHONY; 10 из 11 упомянуты в deploy/README.md, `deploy-down` — без ссылки, но это парная цель к `deploy-up`, оставлена.
- AlertKind (monitoring: 4, backups: 3 члена) — у каждого члена >=2 использований (код+тесты).
- deploy/nginx/*: `cloudflare-realip.conf` монтируется (docker-compose.prod.yml:94) и включается в qfl.conf:13; `update-cloudflare-ips.sh` — цель `deploy-cf-ips`; `deploy/certs/` в .gitignore по дизайну.
- Env `.env.prod.example`: DJANGO_LOG_LEVEL, CELERY_BROKER_URL, CELERY_RESULT_BACKEND, SMS_API_KEY читаются в settings (по 1 ссылке) — живые; остальные ключи имеют потребителя в config/apps/compose.
- mypy-override `config.celery`/boto3 в pyproject.toml — соответствуют существующим модулям.

## Пре-существующий долг
Не искался (вне области).
