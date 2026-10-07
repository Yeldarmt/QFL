# Security review ветки `feature/QFL-W13-infra`

База: `86184c5ef51f848c859f6988bc74d6e59919ed30`, HEAD `7a7c460`. Дата: 2026-10-07.
Скоуп: `git diff 86184c5..HEAD` (prod compose, nginx/Cloudflare, `apps/backups`, `apps/monitoring`,
`config/alerts.py`, `config/celery.py`, `config/settings/*`, `backend/Dockerfile`, CI) + `git log -p`
на секреты. Только чтение, код не менялся. Каждая находка перепроверена по коду; там, где возможно, —
по собранному образу `qfl-web-prod` и `docker compose config`.

## Итог

| Severity | # | Кратко |
|---|---|---|
| High | 1 | Токен Telegram-бота уходит в Sentry через хлебные крошки `HttpxIntegration` |
| Medium | 2 | Приватный ключ Firebase запекается в боевой образ; бэкапы удаляемы/подменяемы из интернет-процесса `web` |
| Low | 5 | restore недоверенного дампа суперпользователем; `os.environ` в локальных переменных Sentry; IP origin в репо; origin не привязан к своей зоне CF; root в контейнерах / плавающие теги |
| Info | 7 | см. раздел Info |

---

## High

### H1. Токен бота в Sentry через breadcrumbs `HttpxIntegration` — утечка не закрыта

- `backend/config/alerts.py:57-61` — `httpx.post(f"{TELEGRAM_API}/bot{token}/sendMessage", ...)`.
- `backend/config/sentry.py:100-109` — `sentry_sdk.init(...)` с интеграциями по умолчанию;
  `before_breadcrumb=drop_secret_logs` (`:124-129`) отбрасывает только крошки логгеров
  `apps.accounts.sms*` / `apps.devices.push.console`.
- `backend/config/settings/base.py:408-414` — фикс `"httpx": {"level": "WARNING"}` закрывает
  только путь через **логгер** (stdout и logging-крошки).

Проверено по установленному в `qfl-web-prod` `sentry-sdk 2.71.0`: `HttpxIntegration` входит в
`_AUTO_ENABLING_INTEGRATIONS` и патчит `httpx.Client.send` (им пользуется и модульный `httpx.post`);
после каждого запроса `sentry_sdk/integrations/httpx.py:131-155` вызывает
`add_http_breadcrumb(..., {"url": parsed_url.url, ...})` — путь URL целиком, т. е.
`https://api.telegram.org/bot<TOKEN>/sendMessage`. Это не логгер, уровень `httpx` на него не влияет.
Крошка имеет `category="httplib"` — `drop_secret_logs` её пропускает; `scrub_event` маскирует по
**именам ключей**, а ключ здесь `url` — не секретный.

Сценарий (класс: секрет в телеметрии третьей стороны): при заданном `SENTRY_DSN` любой алерт, ушедший
в Telegram, оставляет крошку с токеном в scope. Типичный путь — ровно тот, что спроектирован:
`create_backup`/`verify_latest_backup` шлют алерт (`services.py:176`, `:251`) и **пробрасывают
исключение** → `CeleryIntegration` отправляет событие ошибки задачи, в его breadcrumbs — URL с
токеном. Токен получает каждый, у кого есть доступ к проекту Sentry (сервис вне РК). С токеном можно
слать поддельные алерты в чат дежурных и читать `getUpdates` бота. Дополнительно при
`SENTRY_TRACES_SAMPLE_RATE > 0` тот же URL попадает в имя/данные span `http.client` транзакции
(`before_send_transaction=scrub_event` его тоже не трогает). Тесты
`tests/test_ingest_alerts.py:80-99` проверяют только `caplog`, не Sentry — поэтому не ловят.

Фикс: в `before_breadcrumb` вырезать/маскировать `/bot<...>/` в `crumb["data"]["url"]` (или
отбрасывать крошки `httplib` к `api.telegram.org`), то же для span-ов в `before_send_transaction`;
либо `disabled_integrations=[HttpxIntegration()]`. Плюс тест на `drop_secret_logs` с такой крошкой.
Если DSN на стенде уже был задан, пока шли user-review этапов 3–4, — проверить события в Sentry и
перевыпустить токен у @BotFather.

---

## Medium

### M1. Приватный ключ service account Firebase запекается в боевой образ

- `backend/Dockerfile:32` — `COPY . .`, `.dockerignore` нет ни в `backend/`, ни в корне.
- `docker-compose.prod.yml:42-60` — у `web`/`worker`/`beat` `volumes: !override` без какого-либо
  монтирования секрета, `secrets:` не используются; при этом `.env.prod.example:233-236` говорит,
  что путь к service account «монтируется секретом при деплое».

Проверено: в локально собранном `qfl-web-prod` лежит `/app/qfl-service-account.json`
(`type=service_account`, есть `private_key`) — файл из `backend/`, он в `.gitignore`, но в
build-контекст попадает. Туда же уезжают `.probe-cache/`, `tests/`, `media/`, кэши линтеров.

Сценарий (класс: секрет в слоях образа): единственный естественный способ дать боевому контейнеру
файл для `QFL_FCM_CREDENTIALS_FILE` при текущем compose — положить его в `backend/`, и тогда ключ
Firebase живёт в слое образа навсегда (переживает ротацию файла на диске), утекает с любым
`docker save`/push в реестр/копией образа и читается любым процессом в контейнере.

Фикс: `backend/.dockerignore` (`*service-account*.json`, `firebase-adminsdk*.json`, `.env*`,
`.probe-cache/`, `tests/`, `.mypy_cache/`, `.pytest_cache/`, `.ruff_cache/`, `media/`) и явное
монтирование файла в prod-compose (`secrets:` или `- ./secrets/fcm.json:/run/secrets/fcm.json:ro`
у `web`/`worker`). Уже собранные образы с ключом удалить/пересобрать.

### M2. Бэкапы удаляемы и подменяемы из интернет-процесса `web`

- `backend/config/settings/prod.py:29-34` — `refuse_missing_backup_storage` выполняется в КАЖДОМ
  боевом процессе, включая gunicorn `web`, т. е. ключи бакета бэкапов обязаны быть в окружении
  интернет-процесса (`env_file: .env.prod` общий для web/worker/beat).
- `docker-compose.prod.yml:143-149` — одна identity SeaweedFS с `["Admin","Read","Write"]`, она же
  у медиа и у бэкапов (`.env.prod.example:268-276` прямо предписывает одни ключ/секрет на стенде).
- `apps/backups/storage.py:86-98` — тот же ключ умеет `delete_objects`; версионирования/object lock
  нет.

Сценарий (класс: отсутствие изоляции резервных копий от основной поверхности атаки): RCE/чтение
окружения в `web` (или утечка медийного ключа) даёт право удалить `daily/*` и тут же испортить базу —
«потеря очков невосстановима» (§7) становится достижимой одним компромиссом. Плюс запись в бакет
открывает L1 (подмена дампа).

Фикс: ключи бэкапа только у `worker` (отдельный env_file или `environment:` на сервис; гард —
только в процессе воркера/команде), отдельная identity без Admin и без Delete для записи
(ротацию — отдельным ключом или lifecycle-правилами хранилища), на внешнем S3 — версионирование
или Object Lock.

---

## Low

### L1. Восстановление недоверенного дампа суперпользователем Postgres

`apps/backups/services.py:237-243` скачивает дамп и манифест из бакета и разворачивает его
`pg_restore` (`postgres.py:160-175`) под учёткой приложения. Учётка приложения — `POSTGRES_USER`
(`base.py:95`), а официальный образ `postgres` делает её **суперпользователем**. sha256 берётся из
манифеста в том же бакете — проверка целостности, не подлинности. Кто может писать в бакет (см.
M2), тот кладёт «свежий» дамп с произвольным SQL (`COPY ... FROM PROGRAM`, создание ролей) →
выполнение команд в контейнере `postgres` и доступ к боевой базе при ближайшей воскресной проверке.
Фикс: приложению — роль без `SUPERUSER` (владелец своей БД), проверке восстановления — отдельная
не-суперпользовательская роль; манифест подписывать HMAC ключом, которого нет в бакете.

### L2. Всё окружение процесса — в локальных переменных событий Sentry

`postgres.py:63-64` — `cli_env()` возвращает `{**os.environ, "PGPASSWORD": ...}`, а
`run_command(args, env)` (`:77-87`) при провале `pg_dump`/`pg_restore` бросает `BackupError`, которое
доходит до Celery → Sentry с `include_local_variables`. `_scrub` (`config/sentry.py:46-73`)
маскирует ключи с `password`/`secret`/`token`/`api_key`, но **не** `QFL_MEDIA_S3_ACCESS_KEY`,
`QFL_BACKUP_S3_ACCESS_KEY` (корня `access_key` нет, `access` — только точное имя), `SENTRY_DSN`,
`*_URL` с кредами внутри (`CELERY_BROKER_URL`, если Redis получит пароль). Sentry режет словарь до
10 ключей, так что утечка частичная и случайная по составу. Сам пароль БД и
`DatabaseParams.password` (`repr=False`, `:45`) закрыты корректно.
Фикс: минимальное окружение для подпроцесса — `{"PATH": ..., "PGPASSWORD": ..., "LANG": ...}`;
в `SECRET_KEY_PARTS` добавить `access_key`.

### L3. IP origin тестового VPS закоммичен

`.claude/tasks/QFL-W13/STAGES.md` и `STAGES-ARCHIVE.md` (журнал этапа 2): `A @ → 34.63.65.104`.
Смысл Cloudflare перед origin — скрыть его адрес; с шагом 7 (firewall) риск закрыт, но привычка
опасна для боевого сервера: при снятом/забытом firewall прямой доступ обходит rate limiting и кеш.
Для боевого сервера IP в репозиторий не писать.

### L4. Доступ к origin ограничен диапазонами CF, но не своей зоной

`deploy/nginx/qfl.conf:299-306`, `deploy/README.md` шаг 7. Firewall и realip доверяют любому
трафику из сетей Cloudflare — а через Cloudflare на этот IP может направить запросы любой его
клиент со своей зоной (свой WAF/rate limit, без ваших правил). Подделать `CF-Connecting-IP` так
нельзя (Cloudflare его перезаписывает), но rate limiting шага 6 обходится. Рекомендация: Cloudflare
Authenticated Origin Pulls (`ssl_client_certificate` CF origin-pull CA + `ssl_verify_client on`).

### L5. Харднинг образов

`backend/Dockerfile` — нет `USER`, gunicorn/celery работают от root; `docker-compose.prod.yml:91,135`
— `nginx:alpine` и `chrislusf/seaweedfs:latest` без закрепления версии/дайджеста (сам комментарий
у nginx это признаёт). Риск — расширение последствий RCE и неконтролируемая подмена образа при
`pull`.

---

## Info (не дефекты, но стоит знать)

1. `docker-compose.prod.yml:141-153` — секрет S3 подставляется в JSON через неэкранированный
   heredoc: `"` или `\` в значении ломает (или дописывает) `identities.json`. Значения задаёт
   оператор — генерировать hex/alnum.
2. `deploy/nginx/update-cloudflare-ips.sh:381` — регулярка CIDR пропускает `0.0.0.0/0` и `::/0`;
   скомпрометированный ответ сделал бы realip доверяющим всем. Результат коммитится и виден в
   диффе; можно дополнительно отвергать префиксы короче /8 (v4) и /16 (v6).
3. Рецепт firewall (README шаг 7) — только IPv4 и только 443. На GCP без IPv6 этого достаточно; на
   обычном VPS Docker публикует 80/443 и на `[::]` — правило панели должно покрывать и IPv6.
   Порт 80 после шага 7 на GCP закрыт; на обычном VPS остаётся открыт миру (только 301, безвредно).
   Убедиться, что в default-сети GCP снято `default-allow-ssh` 0.0.0.0/0, раз SSH идёт через IAP.
4. Сеть compose плоская: `nginx` видит `postgres`/`redis` (без пароля)/SeaweedFS master 9333,
   volume 8080, filer 8888 (без аутентификации, в обход S3-ключей). Наружу ничего из этого не
   опубликовано (проверено `docker compose config`), но компромисс любого контейнера = доступ ко
   всем данным. Можно развести на сети `edge`/`backend`.
5. `apps/backups/postgres.py:140-147` — защита только от совпадения `QFL_BACKUP_RESTORE_DB` с
   рабочей БД; ошибочное значение (имя другой базы на том же сервере) приведёт к
   `DROP DATABASE ... WITH (FORCE)` этой базы. Конфиг оператора, но можно требовать префикс.
6. README не предписывает `chmod 600 .env.prod`; `.gitignore` не ловит варианты вида
   `.env.prod.bak`/`.env.prod.old` (можно `.env.prod*` с `!.env.prod.example`).
7. Дампы в бакете не шифруются и содержат ПДн (телефоны). §7 требует локализации в РК — внешнее
   S3 для боевых бэкапов должно быть в Казахстане, либо дамп шифровать до выгрузки.

---

## Проверено и чисто

- **Секреты в истории.** `git log -p 86184c5..HEAD`: нет приватных ключей/сертификатов, токенов
  ботов (`\d+:[\w-]{35}`), AWS/GCP ключей, DSN с ключом, паролей со значениями. Пароль `restore`
  в README — одноразовый контейнер рецепта восстановления. Тестовые токены помечены как тестовые.
  В git отслеживаются только `.env.example` и `.env.prod.example`, все секретные значения пусты.
  `.env.prod`, `deploy/certs/`, `*service-account*.json` — в `.gitignore`; `git ls-files` по
  `deploy/` — только README, два конфига nginx и скрипт.
- **Токен бота в логах.** Логгер `httpx` на WARNING (`base.py:414`); в `config/alerts.py` ветки
  ошибок логируют только код статуса/тип исключения, без объекта ошибки и трейсбека; `fcm.py`
  аналогично. Другие httpx-клиенты (`providers/kff/client.py`, `accounts/jwks.py`,
  `scripts/audit_media.py`) ходят на URL без секретов. Локальная переменная `token` в Sentry
  маскируется корнем `token`. Остаётся только H1 (крошки/спаны Sentry).
- **Реальный IP.** `cloudflare-realip.conf` подключён на уровне `http` (действует на оба server),
  `set_real_ip_from` — только официальные диапазоны CF, `real_ip_header CF-Connecting-IP`; прямой
  запрос с поддельным заголовком не подменяет адрес. `X-Forwarded-For` nginx **перезаписывает**
  одним `$remote_addr` (`qfl.conf:326`), `QFL_NUM_PROXIES=1` → DRF берёт последний элемент = адрес
  от realip. Код нигде не читает `X-Forwarded-For`/`X-Real-IP`/`CF-Connecting-IP` напрямую.
  `X-Forwarded-Proto` выставляется nginx всегда — `SECURE_PROXY_SSL_HEADER` не подделывается.
- **Подстановка в shell/pg_dump/pg_restore.** `subprocess.run` со списком аргументов, без shell;
  пароль только в `PGPASSWORD`, не в argv; имена таблиц/БД в SQL — через `psycopg.sql.Identifier`;
  ключи бакета разбираются строго по формату и в локальные пути не попадают (файлы — фиксированные
  имена во временном каталоге). Параметры подключения — из настроек, не из пользовательского ввода.
- **Пароли в repr/логах бэкапов.** `DatabaseParams.password` — `repr=False`; в тексты
  ошибок/алертов идут `args[0]` и хвост stderr `pg_dump`/`pg_restore` и сообщения psycopg/boto3 —
  без пароля и секрета S3. Лог успеха — только ключ объекта и числа.
- **Порты compose.** `docker compose config` слияния `docker-compose.yml` + `docker-compose.prod.yml`:
  опубликованы только `nginx` 80/443; `postgres`, `redis`, `web` — `ports: !override []`,
  `seaweedfs` портов не публикует. Дев-`.env` в прод-окружение не подмешивается (проверено маркером).
  Bind-mount кода разработки снят.
- **TLS/сертификаты.** Origin CA монтируется `:ro` из неотслеживаемого каталога; без него nginx не
  стартует (нет тихого отката на HTTP); 80 — только 301; TLS 1.2/1.3; HSTS в `prod.py`.
- **Права файлов.** В git: конфиги 644, скрипт 755; скрипт выставляет 644 на сгенерированный
  файл; README предписывает `chmod 600` на ключ Origin CA и swapfile.
- **Мониторинг.** Алерты фэнтези/очереди несут только pk, номера туров и числа; заголовок
  `qfl_sent_at` влияет лишь на число в алерте (подделать может только тот, кто пишет в брокер).
- **Гарды prod.** Пустые S3-переменные, `console`-провайдеры SMS/push, пустой `DJANGO_SECRET_KEY`
  роняют старт громко.
- **CI/Dockerfile.** Ключ PGDG качается по HTTPS и подключается через `signed-by` — стандартная
  практика.
