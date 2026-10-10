# Деплой QFL (§7 ТЗ, неделя 13)

Разворачивается **вручную, на настоящем VPS** — у агента нет доступа к ps.kz/Hoster.kz,
домену или оплате (решение kickoff этапа 1 недели 13). Этот файл — рецепт для того, кто
держит сервер.

## Что уже готово (этап 1)

- `docker-compose.prod.yml` — прод-профиль поверх `docker-compose.yml`: боевой образ
  (`requirements/base.txt`), `nginx` (реверс-прокси + статика), `SeaweedFS` (файловое
  хранилище — **не minio**, см. ниже).
- `deploy/nginx/qfl.conf` — конфиг nginx.
- `.env.prod.example` — шаблон боевого окружения.
- `Makefile` цели `deploy-*` (`make help`).

## Что добавил этап 2: Cloudflare перед nginx

- `deploy/nginx/qfl.conf` — 443 с сертификатом Cloudflare Origin CA, 80 — только редирект на
  https; реальный IP клиента из `CF-Connecting-IP`, но только от адресов Cloudflare.
- `deploy/nginx/cloudflare-realip.conf` — диапазоны Cloudflare, сгенерированы
  `make deploy-cf-ips` (раз в несколько месяцев — перегенерировать и закоммитить; заодно
  обновить и firewall, см. «Cloudflare», шаг 7 — у них один источник, но живут раздельно).
- `deploy/certs/` — сюда кладутся `origin.pem`/`origin.key` (в git не идут). Без них nginx не
  стартует — нарочно: молча уехать на HTTP хуже, чем громко упасть.
- Настройка самого Cloudflare — раздел «Cloudflare» ниже (это дашборд, не код).

## Что добавил этап 3: бэкапы Postgres

- `apps/backups` — суточный `pg_dump` в бакет `qfl-backups`, еженедельная проверка
  восстановления, контроль свежести; все провалы — алертом в Telegram (`source=backup`).
- `QFL_BACKUP_S3_*` в `.env.prod` — без них боевой процесс не поднимается.
- Цели `deploy-backup-schedule`, `deploy-backup`, `deploy-backup-verify`.
- Подробности и рецепт восстановления — раздел «Бэкапы Postgres» ниже.

## Что добавил этап 4: алерты на задержку очереди и аномалии данных

- `apps/monitoring` — зонд задержки очереди Celery раз в минуту (`source=celery`) и сверка
  данных фэнтези раз в 15 минут (`source=fantasy`): очки туров против независимого счёта и
  целостность сыгранных матчей. Канал — тот же Telegram, что у ingest и бэкапов.
- `QFL_QUEUE_LAG_THRESHOLD_SEC` / `QFL_QUEUE_LAG_REPEAT_MINUTES` в `.env.prod` — необязательны,
  умолчания 120 с и 30 мин.
- Цель `deploy-monitoring-schedule`. Подробности и проверка — раздел «Алерты мониторинга» ниже.

## Отступление от §7: SeaweedFS вместо minio

§7 ТЗ называет конкретно minio. При реализации этого этапа выяснилось (проверено напрямую —
Docker Hub API, quay.io, прямая раздача бинарника с `dl.min.io`), что свободно затянуть образ
minio на сегодня нельзя ни одним из трёх независимых каналов — распространение закрыто.
Решение пользователя: SeaweedFS — открытый, активно обновляемый S3-совместимый сервер.
Код Django (`config/settings/prod.py`, `S3Boto3Storage`) от конкретного сервера не зависит —
любой S3-совместимый бэкенд с path-style-адресацией подойдёт без правок, кроме имени сервиса
в `QFL_MEDIA_S3_ENDPOINT_URL`. Если однажды появится доступ к настоящему minio (платная
подписка или свои креды) — переключение обратно не требует правки кода, только замены сервиса
в `docker-compose.prod.yml`.

## Минимальные требования к серверу: нужен swap на машинах с 1 ГБ RAM

Проверено на реальном бесплатном VPS (Google Cloud e2-micro, 1 ГБ RAM, Always Free tier,
§7-альтернатива для теста/демо — боевой сервер в Казахстане заведёт заказчик отдельно): весь
прод-стек (7 контейнеров — `postgres`/`redis`/`seaweedfs`/`nginx`/`web`/`worker`/`beat`)
без swap на такой машине приводит не просто к медленной работе, а к **полному сетевому
коллапсу хоста** — контейнеры уходят в цикл падение/рестарт (нехватка памяти под нагрузкой),
частое создание/удаление `veth`-интерфейсов Docker при каждом рестарте вызывает конкуренцию за
`iptables` (`xtables contention detected`) и в итоге ломает сеть самой VM — становятся
недоступны даже служебные адреса (`169.254.169.254`), включая SSH. Увидено не один раз, не
разовая случайность. Восстановление без диагностики: перезагрузка VM, с диагностикой (serial
console — единственный канал, не зависящий от сломанной сети самой VM) — `journalctl`/
`/var/log/syslog` на самой машине.

Фикс — добавить 2 ГБ swap **до** первого подъёма полного стека (на машинах с 1 ГБ RAM и
меньше; на 2+ ГБ не требовалось):

```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab   # переживает перезагрузку VM
```

После этого полный стек поднимается и держится стабильно (своп используется как подстраховка
под пиковую нагрузку — несколько сотен МБ в зафиксированном прогоне, — не как постоянная
подкачка).

Одного swap мало, если к стенду ходят люди: при стандартном `vm.swappiness=60` ядро вытесняет
простаивающий gunicorn `web` наравне с остальными процессами, и первый запрос после паузы
ждёт подкачку 5–15 с — клиент обрывает его по таймауту, nginx пишет `499` (сухой прогон 2
закрытого теста, своп ~830 МБ, из них `weed` 141 МБ и `web` ~150 МБ). Ещё два шага на 1 ГБ:

```bash
# Ops Agent (графики памяти/CPU в консоли GCP) держит в RAM ~70 МБ; алерты очереди и
# сверки идут нашим мониторингом в Telegram и от него не зависят.
sudo systemctl disable --now google-cloud-ops-agent google-cloud-ops-agent-opentelemetry-collector google-cloud-ops-agent-fluent-bit
# Кеш файлов отдавать охотнее, чем память процессов; файл переживает перезагрузку.
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-qfl-swap.conf && sudo sysctl -p /etc/sysctl.d/99-qfl-swap.conf
```

Своп на pd-standard медленный сам по себе (~20 IOPS на 30 ГБ, подкачка 2–3 МБ/с), поэтому
третий шаг — zram, сжатый своп в RAM, с приоритетом выше дискового. Модуль у ядра GCP — в
`linux-modules-extra` (~470 МБ на диске) и привязан к версии ядра: после обновления ядра и
перезагрузки zram не поднимется, пока не поставлен пакет нового ядра — останется дисковый своп.

```bash
nohup sh -c 'sudo apt-get update && sudo apt-get install -y linux-modules-extra-$(uname -r) zram-tools' > ~/zram.log 2>&1 &
# После `Done`:
printf 'ALGO=zstd\nPERCENT=50\nPRIORITY=100\n' | sudo tee /etc/default/zramswap \
  && sudo systemctl enable zramswap && sudo systemctl restart zramswap && swapon --show
```

Уже вытесненное само в RAM не вернётся, а `swapoff -a` при свопе больше свободной памяти
не пройдёт — `web` возвращается в RAM перезапуском (`restart web`). Замер на стенде: холодный
запрос после 10 минут простоя 5–15 с → 5,9 с (Ops Agent + swappiness) → 3,3 с (+ zram) →
1,1 с (+ `web` одним процессом на потоках, worker `--concurrency 1`, `docker-compose.prod.yml`).

Цена одного процесса celery — задачи идут строго по очереди: долгая задержит `sync_live_matches`
на всю свою длину. На стенде самые долгие — `create_backup` ~10 с и `verify_backup` ~20 с (порог
алерта очереди — 120 с), и стоят они в 04:00/05:00, вне матчей. Новая задача дольше минуты или
бэкап на большой базе — повод вернуть `--concurrency 2` на машине с запасом памяти.

## Что НЕ входит в этап 1 (сознательно)

- **TLS** — закрыт этапом 2 (Cloudflare, см. ниже).
- **Боевой SMS-провайдер** — отдельный тикет (§12 ТЗ, решение kickoff этапа 1 недели 13).
  Пока `QFL_SMS_PROVIDER=console`, боевой процесс **не поднимется вовсе**
  (`config/settings/guards.py::refuse_dev_only_sms_provider`). Для проверки ИНФРАСТРУКТУРЫ
  (не входа по SMS) можно временно подставить в `.env.prod` любое небанальное значение —
  этого хватает, чтобы `web`/`worker`/`beat` стартовали (`guards.py` проверяет только «не
  `console`»), **но не хватает** для `manage.py migrate`/`collectstatic` и любой другой
  команды: система проверок Django (`apps/accounts/checks.py::check_accounts_config`,
  `accounts.E001`) отдельно и строже проверяет код против списка РЕАЛЬНО зарегистрированных
  поставщиков (сегодня в нём один — `console`) и обрывает команду ошибкой на любом другом
  значении, включая заглушку. Проверено этим же прогоном — `migrate` с `QFL_SMS_PROVIDER=
  mobizon` падает на `accounts.E001` без `--skip-checks`. Для одноразовой проверки
  инфраструктуры до появления реального провайдера — `--skip-checks` явно, только на время
  проверки, не как обычный способ деплоя:
  ```bash
  docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
    run --rm web python manage.py migrate --skip-checks
  docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
    run --rm web python manage.py collectstatic --noinput --skip-checks
  ```
  `make deploy-migrate`/`make deploy-collectstatic` НЕ содержат `--skip-checks` нарочно: как
  только SMS-тикет закроется, обычные команды снова должны проходить проверки, а не тихо
  скрывать их до следующего аудита.

## Первый разворот

```bash
# На машине с 1 ГБ RAM или меньше — СНАЧАЛА swap (см. «Минимальные требования к серверу»
# выше), иначе следующий шаг (deploy-up) рискует уронить сеть самой VM:
#   sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile \
#     && sudo swapon /swapfile && echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# На VPS, из корня репозитория:
cp .env.prod.example .env.prod && chmod 600 .env.prod   # в нём все пароли и ключи стенда
# Сертификат Cloudflare Origin CA (см. «Cloudflare», шаг 3) — до deploy-up, иначе nginx не
# стартует:
mkdir -p deploy/certs   # origin.pem и origin.key — сюда, chmod 600 на ключ
# Ключ service account Firebase для пушей — сюда, под именем из QFL_FCM_CREDENTIALS_FILE
# (`fcm-service-account.json`). В git и в образ он не попадает (`backend/.dockerignore`),
# в `web` и `worker` каталог смонтирован как /run/secrets только для чтения:
mkdir -p deploy/secrets && chmod 700 deploy/secrets
# Заполнить .env.prod: DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS, POSTGRES_USER/PASSWORD,
# QFL_MEDIA_S3_ACCESS_KEY/SECRET_KEY/BUCKET, QFL_BACKUP_S3_* (на стенде — те же ключ и
# секрет, что у медиа) — минимум для подъёма; SMS/push/Sentry можно донастроить после
# первого смок-теста.

make deploy-build
make deploy-up
# Дать SeaweedFS подняться (несколько секунд) — бакет создаётся сам на первую загрузку
# (`-s3.autoCreateBucket`, включено по умолчанию для identity с правом Admin), отдельного
# шага инициализации не нужно. Затем — ДО первого реального запроса, не после: между
# `deploy-up` и `deploy-collectstatic` `STORAGES["staticfiles"]`
# (`ManifestStaticFilesStorage`) ещё не собрал манифест, и `/admin/` в этом окне отдаст 500
# (pro-review этапа 1, nit — риск ниже на первом деплое без трафика, но порядок команд
# ниже важен всегда):
make deploy-migrate
make deploy-collectstatic
make deploy-schedule          # синхронизация с источником (ingest) и пересчёт туров (фэнтези)
make deploy-backup-schedule   # расписание бэкапов (см. «Бэкапы Postgres»)
make deploy-monitoring-schedule   # зонд очереди и сверка данных фэнтези (см. «Алерты мониторинга»)
# ↑ Работает как есть, когда QFL_SMS_PROVIDER — настоящий зарегистрированный поставщик.
# До этого (см. «Боевой SMS-провайдер» выше) ВСЕ шесть команд от deploy-migrate до
# deploy-monitoring-schedule падают на проверках Django — для проверки ИНФРАСТРУКТУРЫ без
# ожидания SMS-тикета звать те же `manage.py migrate`, `collectstatic`, `setup_ingest_schedule`,
# `setup_fantasy_schedule`, `setup_backup_schedule`, `setup_monitoring_schedule` напрямую с
# `--skip-checks`, не через `make deploy-*` (на работающем стеке — `docker exec qfl-worker-1
# python manage.py <команда> --skip-checks`: второй контейнер на 1 ГБ RAM лишний).
# Без deploy-schedule сервер поднят, но не синхронизирует данные и не пересчитывает туры.
```

## Проверка (критерии приёмки этапа 1, см. `STAGES.md`)

```bash
# 1. Процесс поднялся, гейты guards.py не сработали (иначе `web` в рестарт-цикле):
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml ps

# 2. Запрос доходит до Django через nginx (на сервере, в обход Cloudflare; -k — сертификат
# Origin CA браузерам и curl не известен, ему доверяет только Cloudflare):
curl -skI --resolve <ваш-домен>:443:127.0.0.1 https://<ваш-домен>/admin/login/ | head -3
# Ожидается: HTTP/2 200 (не 301 на тот же адрес — это была бы петля редиректов).

# 3. Файл реально лежит в SeaweedFS, не в локальной ФС контейнера — переживает пересоздание.
# `exists()` до и после delete в одном прогоне — самодостаточная проверка, второй инструмент
# (веб-консоль/CLI) не нужен:
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
  exec web python manage.py shell -c "
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
name = default_storage.save('smoke-test.txt', ContentFile(b'ok'))
print('saved as', name, '- exists after save:', default_storage.exists(name))
default_storage.delete(name)
print('exists after delete:', default_storage.exists(name))
"
# Ожидается: True, затем False.

# 4. Миграции применяются отдельным шагом, не при рестарте контейнера — уже гарантировано
# тем, что `deploy-migrate` не входит в `deploy-up`/CMD образа; перезапустите `web` без
# `deploy-migrate` и убедитесь, что контейнер поднимается тем же состоянием БД.
```

## Повторный деплой (новая версия кода)

```bash
git pull
make deploy-build
make deploy-up          # пересоздаёт изменившиеся контейнеры, старые данные — в volumes
make deploy-migrate      # отдельным шагом, ПОСЛЕ подъёма новых контейнеров
make deploy-collectstatic
```

## Cloudflare (этап 2)

Решения kickoff этапа 2: SSL «Full (strict)» с сертификатом Cloudflare Origin CA на nginx;
сервер принимает 443 только от Cloudflare; без Under Attack Mode и Bot Fight Mode на `/api/`.
Поддоменов нет — один домен. Тестовый стенд — `qflkz.xyz` (QFL-closed-test, этап 5; живая проверка
всех шагов ниже — 2026-10-09).

1. **Домен в Cloudflare.** Добавить сайт на бесплатном плане, у регистратора сменить NS на
   выданные Cloudflare (вступает в силу от минут до суток). Бесплатный вариант без оплаты —
   `*.eu.org` (ручная модерация заявки, дни–недели); Freenom (`.tk`/`.ml`) закрыт.
2. **DNS.** Запись `A` `@` → IP сервера, **Proxied** (оранжевое облако). Без «облака» трафик
   идёт мимо Cloudflare, и ничего ниже не работает. Внешний IP тестовой GCP-машины эфемерный:
   после Stop → Start он меняется, и запись надо поправить руками — сверять с
   `gcloud compute instances list --project=qfl-infra`. Старый адрес уходит другому клиенту
   GCP: домен молча начинает отдавать чужой сервер.
3. **Сертификат.** SSL/TLS → Origin Server → Create Certificate (RSA, домен и `*.домен`,
   15 лет). Сертификат → `deploy/certs/origin.pem`, ключ → `deploy/certs/origin.key`
   (`chmod 600`). Ключ показывается один раз — потерян, значит выпустить новый. С машины
   разработчика на VPS — `gcloud compute scp … --tunnel-through-iap`. Затем пересоздать nginx
   (`up -d --no-deps --no-build nginx`) и, если менялся `.env.prod`, `web`.
4. **Режим SSL.** SSL/TLS → Overview → **Full (strict)** — именно его, не «Automatic SSL/TLS»
   (тот выбирает режим сам и на свежей зоне стоял на «Full» без проверки сертификата). Не «Flexible»: в нём Cloudflare
   ходит на сервер по HTTP, nginx отвечает 301 на https, Cloudflare снова идёт по HTTP —
   петля редиректов. Edge Certificates → **Always Use HTTPS** — вкл.
5. **Кеш.** Caching → Cache Rules → Create rule → **Cache Rules** (не Cache Response Rules —
   те решают по ответу, а здесь нужен путь запроса), два правила:
   - `starts_with(http.request.uri.path, "/static/")` → Eligible for cache, Edge TTL —
     «Use cache-control header if present, **bypass cache if not**» (nginx отдаёт
     `public, immutable`, 30 дней). Не вариант «…cache with Cloudflare's default TTL»:
     `add_header` без `always` на `404` заголовка не ставит, и край закешировал бы 404 файла,
     который появится следующим `collectstatic`.
   - `starts_with(http.request.uri.path, "/api/")` → **Bypass cache**. JSON и так не
     кешируется по умолчанию, но правило делает это явным: закешированный приватный ответ —
     это утечка данных одного пользователя другим.
6. **Защита от всплесков.** Security → Security rules → Create rule → Rate limiting rule (в
   старом дашборде — Security → WAF → Rate limiting rules; на бесплатном плане — одно
   правило, окно 10 с; если дашборд предлагает иначе — следовать дашборду):
   - выражение `starts_with(http.request.uri.path, "/api/")`, считать по IP;
   - порог **100 запросов за 10 секунд**, действие Block (Cloudflare отвечает `429`), 10 с.
   Порог нарочно в 5 раз выше `anon` в DRF (`120/min`, `config/settings/base.py`): тонкую
   настройку делает приложение, край режет только флуд. Мобильные операторы сажают многих
   абонентов за один IP (CGNAT) — более жёсткий порог на краю резал бы честных пользователей.
   **Не включать** Under Attack Mode и Bot Fight Mode: их JS-челлендж мобильное приложение
   пройти не может, и в день тура API просто перестанет отвечать.
7. **Закрыть сервер от прямого доступа** — 443 только с диапазонов Cloudflare. Иначе прямой
   запрос на IP обходит и кеш, и rate limiting. На тестовой GCP-машине — правило VPC
   (бесплатно):
   ```bash
   gcloud compute firewall-rules create qfl-allow-cloudflare-https --project=qfl-infra \
     --network=default --direction=INGRESS --action=ALLOW --rules=tcp:443 \
     --source-ranges="$(curl -fsS https://www.cloudflare.com/ips-v4 | paste -sd, -)" \
     --target-tags=qfl-origin
   gcloud compute instances add-tags <vm> --zone=<zone> --project=qfl-infra --tags=qfl-origin
   # и снять теги, которые открывают 80/443 всему интернету:
   gcloud compute instances remove-tags <vm> --zone=<zone> --project=qfl-infra \
     --tags=http-server,https-server
   # Cloudflare изредка добавляет диапазоны: вместе с `make deploy-cf-ips` обновлять и правило,
   # иначе запросы с нового диапазона молча перестанут доходить до сервера:
   gcloud compute firewall-rules update qfl-allow-cloudflare-https --project=qfl-infra \
     --source-ranges="$(curl -fsS https://www.cloudflare.com/ips-v4 | paste -sd, -)"
   ```
   На обычном VPS — фаервол панели провайдера. `ufw` для этого **не годится**: опубликованные
   порты Docker обходят его правила (цепочка `DOCKER` идёт раньше) — если только через ОС, то
   правилами в цепочке `DOCKER-USER`.

   Порт 80 после снятия `http-server` закрыт для всех, и это не поломка: в Full (strict)
   Cloudflare ходит на сервер только по 443, редирект http → https делает край (Always Use HTTPS).
8. **SSH только через IAP.** Дефолтные правила сети GCP открывают 22 (`default-allow-ssh`) и
   3389 (`default-allow-rdp`) всему интернету. Сначала узкое правило, проверка входа — потом
   удаление широких:
   ```bash
   gcloud compute firewall-rules create qfl-allow-iap-ssh --project=qfl-infra \
     --network=default --direction=INGRESS --action=ALLOW --rules=tcp:22 \
     --source-ranges=35.235.240.0/20
   gcloud compute ssh <vm> --zone=<zone> --project=qfl-infra --tunnel-through-iap --command='echo ssh-ok'
   gcloud compute firewall-rules delete default-allow-ssh default-allow-rdp --project=qfl-infra --quiet
   ```
   Кнопка SSH в веб-консоли GCP после этого может не заходить; аварийный вход — serial console,
   firewall её не касается.

**HSTS.** `config/settings/prod.py` шлёт HSTS на год с `includeSubDomains` и `preload`.
Браузер, раз открыв домен, год не пустит ни его, ни любой поддомен по HTTP — на домен с
другими сайтами без HTTPS это не ставить. `preload` — только директива, в список браузеров
домен сам не попадает.

### Проверка (критерии приёмки этапа 2, см. `STAGES.md`)

```bash
# AC-4. TLS без петли редиректов, http → https (с любой машины):
curl -sI https://<домен>/admin/login/ | head -1          # HTTP/2 200
curl -sI http://<домен>/ | grep -i '^location'           # https://<домен>/

# AC-1. Реальный IP: со своей машины запрос по IPv4 (`-4` — чтобы сверять адрес того же
# семейства, что увидит Cloudflare), затем на сервере логи nginx (`make deploy-logs` — это web):
curl -4 -s -o /dev/null https://<домен>/admin/login/; curl -4 -s https://<домен>/cdn-cgi/trace | grep ^ip=
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml logs nginx | grep admin/login | tail -1
# Первое поле — тот же адрес, что `ip=` из trace (так клиента видит сам Cloudflare), не 104.x/172.6x.
# Не сверять с ifconfig.me: за VPN/двумя каналами у машины разные внешние адреса на разные
# соединения (на прогоне 2026-10-09 — два адреса вперемешку), и сравнение врёт.
# Подмена мимо Cloudflare — ДО шага 7, пока прямой доступ на 443 открыт:
curl -4 -skI --resolve <домен>:443:<IP сервера> -H "CF-Connecting-IP: 6.6.6.6" https://<домен>/admin/login/
# В логе nginx — ваш настоящий IP, не 6.6.6.6. ПОСЛЕ шага 7 тот же запрос должен повиснуть по
# таймауту (сервер с вашего адреса недоступен) — это проверка самого firewall.

# AC-2. Кеш: статика — HIT со второго раза, API — никогда. Именно GET (`-D -`), не HEAD
# (`-I`): на HEAD Cloudflare объект в кеш кладёт не всегда, и HIT может не появиться вовсе.
for i in 1 2; do curl -s -o /dev/null -D - https://<домен>/static/admin/css/base.css | grep -i cf-cache-status; done
# Ожидается: MISS (или EXPIRED), затем HIT.
curl -s -o /dev/null -D - https://<домен>/api/v1/config/ | grep -i cf-cache-status   # DYNAMIC (с правилом Bypass — тоже DYNAMIC)

# AC-3. Rate limiting: 200 запросов параллельно (уложиться в окно 10 с) — часть должна
# получить 429. Путь нарочно несуществующий: Django отвечает 404 ещё до DRF, и 429 здесь
# может прийти только от Cloudflare, а не от троттлинга приложения (`anon` 120/min).
# Гнать с ОДНОГО внешнего адреса — правило считает по IP. Проще всего с самого сервера (у него
# один IP, запрос всё равно идёт через Cloudflare); с машины за VPN счёт делится между адресами,
# и до порога не доходит ни один (2026-10-09: с Mac 199×404 / 1×429, с VPS ровно 100 / 100):
seq 200 | xargs -P 20 -I{} curl -4 -s -o /dev/null -w "%{http_code}\n" https://<домен>/api/v1/rl-check/ | sort | uniq -c
# Ожидается: около 100 × 404 и остальные 429. Через 10–20 с снова 404.

# AC-5.3 (QFL-closed-test). После шага 7 прямой 443 закрыт — с любой машины, кроме Cloudflare:
curl -k -m 10 -s -o /dev/null -w "direct: %{http_code}\n" https://<IP сервера>/   # direct: 000 (таймаут)
```

## Бэкапы Postgres (этап 3)

Решения kickoff этапа 3: суточный дамп в 04:00 по Алматы; ротация — 7 суточных плюс последний
дамп каждой из 4 предыдущих недель (обычно воскресный), около пяти недель истории; проверка
восстановления по воскресеньям в 05:00 в отдельную базу `qfl_restore_check` на том же
Postgres; контроль свежести каждые 6 ч, порог — 26 ч.

**Что лежит в бакете.** Пара `daily/qfl-<UTC>.dump` (`pg_dump --format=custom`) и
`daily/qfl-<UTC>.json` — манифест: число строк в каждой таблице, посчитанное **в том же
снапшоте**, что и дамп, плюс sha256 дампа. Манифест выгружается последним: дамп без него —
оборванная выгрузка, следующий бэкап её удалит.

**Где хранить.** На стенде — тот же SeaweedFS, что медиа, с теми же ключом и секретом. Но
SeaweedFS лежит на том же диске, что и база: умрёт диск — пропадёт и то и другое. На боевом
сервере `QFL_BACKUP_S3_*` указывают на внешнее S3-совместимое хранилище (бакет создаётся сам на
первый бэкап); код при этом не меняется.

**Клиент Postgres.** `pg_dump`/`pg_restore` из `postgresql-client-16` (PGDG, `backend/Dockerfile`):
мажор клиента обязан совпадать с сервером `postgres:16`. Меняете образ Postgres — меняйте и
клиент; тест `test_pg_client_major_matches_the_server` упадёт, если они разойдутся.

**Пока нет боевого SMS-провайдера.** `deploy-backup`/`deploy-backup-verify` не проверяют
конфигурацию Django — бэкап не должен ждать SMS-тикета. `deploy-backup-schedule` проверяет,
поэтому на стенде его зовите с `--skip-checks`, как `migrate`:
```bash
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
  run --rm web python manage.py setup_backup_schedule --skip-checks
```

### Проверка (критерии приёмки этапа 3, см. `STAGES.md`)

```bash
# AC-1. Бэкап лежит вне контейнера postgres — в бакете, с манифестом:
make deploy-backup
# Ожидается: «Бэкап <время>: N байт, таблиц T, строк R; удалено ротацией: 0».
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml run --rm web \
  python -c "import django; django.setup(); from apps.backups.storage import S3BackupStorage; \
[print(o.key, o.size) for o in S3BackupStorage.from_settings().list('daily/')]"
# Ожидается: пара .dump/.json с одним временем, размер .dump > 0.

# AC-3. Восстановление в отдельную базу, сверка с манифестом:
make deploy-backup-verify
# Ожидается: «Восстановление OK: бэкап <время>, таблиц T, строк R — совпадает с манифестом»,
# и та же строка в логе. Временной базы после проверки нет:
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml exec postgres \
  psql -U <POSTGRES_USER из .env.prod> -d postgres -tc "SELECT datname FROM pg_database WHERE datname LIKE 'qfl_restore%'"

# AC-2 / AC-4. Алерты: остановить хранилище и снять бэкап — в Telegram «QFL backup: бэкап не
# удался», команда завершается ошибкой. Затем вернуть хранилище.
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml stop seaweedfs
make deploy-backup; echo "exit=$?"
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml start seaweedfs
# SeaweedFS отвечает не сразу: следующие команды — после `healthy` в `ps seaweedfs`.
```

### Полное восстановление на отдельном инстансе (AC-6, авария)

Еженедельная проверка разворачивает дамп на том же сервере. Сценарий ниже — то, что делают
при аварии и при user-review: свежий Postgres без единого общего тома с боевым.

```bash
# 1. Забрать дамп из бакета (имя — из списка выше, AC-1) в каталог на хосте:
mkdir -p /tmp/qfl-restore
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml run --rm \
  -v /tmp/qfl-restore:/restore web python -c "import django; django.setup(); \
from apps.backups.storage import S3BackupStorage; from pathlib import Path; \
S3BackupStorage.from_settings().download('daily/qfl-<UTC>.dump', Path('/restore/qfl.dump'))"

# 2. Отдельный Postgres 16 — своя сеть, свой анонимный том, ничего общего с боевым стеком.
# `sleep 3` после pg_isready нужен: официальный образ на первом старте отвечает «ready», затем
# перезапускается после initdb, и pg_restore в это окно получает отказ.
docker network create qfl-restore
docker run -d --name qfl-restore-db --network qfl-restore \
  -e POSTGRES_DB=qfl -e POSTGRES_USER=qfl -e POSTGRES_PASSWORD=restore postgres:16-alpine
docker run --rm --network qfl-restore -v /tmp/qfl-restore:/restore -e PGPASSWORD=restore \
  postgres:16-alpine sh -c 'until pg_isready -q -h qfl-restore-db; do sleep 1; done; sleep 3; \
  pg_restore --no-owner --no-privileges --exit-on-error -h qfl-restore-db -U qfl -d qfl /restore/qfl.dump'

# 3. Django на восстановленной базе: миграции уже все на месте, данные читаются.
docker run --rm --network qfl-restore --env-file .env.prod -e POSTGRES_HOST=qfl-restore-db \
  -e POSTGRES_USER=qfl -e POSTGRES_PASSWORD=restore -e POSTGRES_DB=qfl qfl-web-prod \
  sh -c 'python manage.py migrate --skip-checks && python manage.py shell -c \
  "from apps.fantasy.models import FantasyTeam; print(FantasyTeam.objects.count())"'
# Ожидается: «No migrations to apply.» и число команд фэнтези — как на бою.

# 4. Убрать за собой:
docker rm -f qfl-restore-db && docker network rm qfl-restore && rm -rf /tmp/qfl-restore
```

При настоящей аварии шаги 2–3 делаются уже на новом сервере: поднять стек `make deploy-up`
с пустым `pgdata_prod` и вместо шага 2 выполнить `pg_restore` в его `postgres`
(`--no-owner --no-privileges` — роли нового кластера могут называться иначе).

## Алерты мониторинга (этап 4)

**Задержка очереди.** beat раз в минуту ставит зонд `monitoring.probe_queue_lag`; время
постановки едет в заголовке задачи (`config/celery.py`), воркер сравнивает его с часами. Дольше
`QFL_QUEUE_LAG_THRESHOLD_SEC` — алерт «QFL celery: очередь задач отстаёт» с секундами ожидания,
повтор не чаще `QFL_QUEUE_LAG_REPEAT_MINUTES`, по возвращении под порог — «очередь задач
восстановилась». Наглухо забитая очередь даёт алерт, когда до зонда дойдёт черёд. **Мёртвый
воркер зонд не видит вовсе** — вне этапа; `restart: unless-stopped` поднимает упавший контейнер.

**Данные фэнтези.** `monitoring.audit_fantasy_data` раз в 15 минут пересчитывает каждый
незафиксированный тур независимым кодом (`apps/monitoring/independent_scoring.py` — тот же, что
у сверки недели 4) и сравнивает с очками игроков и начислениями команд, записанными движком;
заодно ищет сыгранные матчи без состава клуба и с голами в событиях, не сходящимися со счётом.
Алерт — только если одна и та же проблема видна два прохода подряд (иначе ловилась бы гонка с
пересчётом раз в 5 минут), повторно о той же проблеме не пишет. Тур с идущим матчем не сверяется.

Как и `deploy-backup-schedule`, без боевого SMS-провайдера расписание заводится с `--skip-checks`:
```bash
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml \
  run --rm web python manage.py setup_monitoring_schedule --skip-checks
```

### Проверка (критерии приёмки этапа 4, см. `STAGES.md`)

```bash
PROD="docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml"

# AC-1 / AC-2. Остановить воркер дольше порога — beat тем временем копит зонды:
$PROD stop worker; sleep 180; $PROD start worker
# Ожидается в Telegram: «QFL celery: очередь задач отстаёт» с lag_sec ≈ 180 (самый старый зонд),
# следом, как только воркер дойдёт до свежего зонда, — «очередь задач восстановилась».
# Второго алерта о задержке нет: накопленные зонды попадают в паузу повтора.

# AC-3. Нужен тур с очками (на пустом стенде сверять нечего). Подмена и два прохода сверки —
# одной командой: движок пересчитывает тур раз в 5 минут и вернёт число раньше, чем расписание
# (раз в 15 минут) успеет увидеть подмену дважды. Ожидается: первый проход — без алерта, второй
# — «QFL fantasy: очки расходятся с независимым расчётом» с «движок N+4, расчёт N».
$PROD run --rm web python manage.py shell -c "from apps.fantasy.models import PlayerRoundPoints as P; \
from apps.monitoring.fantasy_audit import audit_fantasy_data as a; \
r = P.objects.filter(points__gt=0, round__status='provisional').first(); r.points += 4; r.save(); \
print(a()); print(a())"
# Следующий пересчёт движка (≤ 5 мин) вернёт число сам.
```

## Сборки приложения для закрытого теста (QFL-closed-test, этап 4)

Android и iOS собираются против стенда `https://qflkz.xyz`. iOS — бета-сборка `kz.qfl.qfl.beta`
на Apple Developer аккаунте друга: основной `kz.qfl.qfl` остаётся свободным для аккаунта
заказчика. Team ID, `.p8`, `GoogleService-Info.plist` и `google-services.json` в git не
попадают.

Ключи сборки (`--dart-define`) — одни на обе платформы:

| Ключ | Значение на стенде | Зачем |
|---|---|---|
| `QFL_API_BASE_URL` | `https://qflkz.xyz` | без него сборка ходит на `localhost` |
| `SENTRY_DSN` | DSN мобильного проекта Sentry | пусто — Sentry выключен |
| `SENTRY_ENVIRONMENT` | `closed-test` | отделить события стенда от боя |
| `QFL_APP_VERSION` | как `version:` в `pubspec.yaml` | сверка `min_app_version` |
| `QFL_CLIENT_KEY` | ключ из правила WAF (ниже, «Стенд закрытого теста») | без него `/api/` и `/media/` стенда отвечают 403 |

`QFL_INVITE_LINK_BASE` и `QFL_TELEGRAM_REDIRECT_URI` не задаются: на тесте остаётся схема
`qfl://`, Universal Links отложены до аккаунта заказчика (W14).

```bash
# Общие ключи — один раз в shell:
DEFINES=(--dart-define=QFL_API_BASE_URL=https://qflkz.xyz \
  --dart-define=SENTRY_DSN=<dsn> --dart-define=SENTRY_ENVIRONMENT=closed-test \
  --dart-define=QFL_APP_VERSION=1.0.0 --dart-define=QFL_CLIENT_KEY=<ключ>)

# Android: APK для установки тестерам напрямую (Telegram-вход — SHA-256 ключа подписи
# этой сборки должен быть зарегистрирован в BotFather).
cd mobile && flutter build apk --release "${DEFINES[@]}"

# iOS: номер сборки растёт с каждой заливкой в TestFlight, иначе App Store Connect её отвергнет.
cd mobile && flutter build ipa --release --build-number=<N> "${DEFINES[@]}"
# → build/ios/ipa/*.ipa, залить через Transporter или `xcrun altool`.
```

### Однократная подготовка iOS (аккаунт друга)

1. Apple Developer → Identifiers: App ID `kz.qfl.qfl.beta`, capabilities **Sign In with Apple**
   и **Push Notifications**.
2. Keys: APNs-ключ (.p8) → Firebase `qfl-project-360d5` → новое iOS-приложение
   `kz.qfl.qfl.beta` → Cloud Messaging → загрузить ключ (Key ID, Team ID). Скачанный плист
   положить рядом с основным как `mobile/ios/Runner/GoogleService-Info-dev.plist` (оба в
   `.gitignore`). Подменять ничего не нужно: фаза сборки «Select Firebase Plist»
   (`mobile/ios/scripts/select_firebase_plist.sh`) кладёт в приложение тот плист, чей
   `BUNDLE_ID` совпал с bundle ID сборки, — и в Debug, и в TestFlight; совпадения нет — сборка падает.
3. BotFather → бот входа → Native App → iOS: bundle ID `kz.qfl.qfl.beta` и Team ID.
4. App Store Connect: приложение с bundle ID `kz.qfl.qfl.beta`, тестеры — внутренние
   (пользователи App Store Connect команды друга), без Beta App Review.
5. Локально: `cp mobile/ios/Flutter/Beta.local.xcconfig.example mobile/ios/Flutter/Beta.local.xcconfig`
   и вписать Team ID. Без файла собирается основная конфигурация `kz.qfl.qfl` без команды.

На стенде (`.env.prod`):

```bash
QFL_APPLE_CLIENT_IDS=kz.qfl.qfl.beta     # включает кнопку Apple (`/config/` apple_sign_in_enabled)
QFL_TELEGRAM_PLATFORMS=android,ios       # кнопка Telegram на iPhone — после шага 3
```

### Проверка

```bash
# AC-4.3: bundle ID и Team ID — только из локального файла.
git grep -n "DEVELOPMENT_TEAM\|kz.qfl.qfl.beta" -- mobile/ios   # только *.example и комментарии
# AC-4.6: окружение APNs в собранной для TestFlight сборке — боевое.
unzip -oq build/ios/ipa/*.ipa -d /tmp/qfl-ipa && \
  codesign -d --entitlements :- /tmp/qfl-ipa/Payload/Runner.app | grep -A1 aps-environment
# Ожидается: <string>production</string>. Debug на устройстве — development.
```

`flutter run --release` на своё устройство не подпишется: Release просит боевой APNs, а профиль
разработки его не несёт. На устройстве отлаживаются Debug и Profile, Release — `flutter build ipa`.

## Стенд закрытого теста на VPS (QFL-closed-test, этап 6)

Стенд — боевой стек с провайдером `replay`: туры 1–2 сезона-2026 повторяются из фикстуры с
множителем скорости (`apps/providers/replay_stand.py`). Отличия от боя — только в `.env.prod` и
трёх шагах ниже.

### `.env.prod` стенда

```bash
QFL_DATA_PROVIDER=replay
QFL_REPLAY_STAND=1
QFL_MOCK_MEDIA_BASE_URL=https://qflkz.xyz   # ссылки на медиа стенда (`/media/mock/...`)
QFL_CLUB_LOGOS_ENABLED=true
QFL_PLAYER_PHOTOS_ENABLED=true
QFL_CLUB_KIT_IMAGES_ENABLED=true
QFL_APPLE_CLIENT_IDS=kz.qfl.qfl.beta
QFL_TELEGRAM_PLATFORMS=android,ios
```

Провайдер задаётся ТОЛЬКО здесь, не `export` в shell: на прогоне AC-2.5 рестарт поднял стенд с
`mock` и записал туры повтора сыгранными (ложный пуш тестерам). Теперь web, worker и beat на
старте сверяют env с базой (`stand_config_conflict`) и при расхождении не поднимаются — в
`docker compose logs` будет `ImproperlyConfigured` с причиной.

### Ключ Firebase для пушей

Без него каждая рассылка падает `ImproperlyConfigured` ещё до журнала `PushDelivery` — пушей нет
вовсе, и снаружи это выглядит как «никому не пришло» (сухой прогон 2026-10-09). Ключ — JSON
service account проекта `qfl-project-360d5`, тот же, что локально (`backend/qfl-service-account.json`,
вне git):

```bash
# С Mac (обычный терминал — нужен SSH-ключ):
gcloud compute scp backend/qfl-service-account.json <vm>:~/QFL/deploy/secrets/fcm-service-account.json \
  --zone=<zone> --project=<project> --tunnel-through-iap
# На VPS:
chmod 600 deploy/secrets/fcm-service-account.json
# в .env.prod: QFL_PUSH_PROVIDER=fcm, QFL_FCM_CREDENTIALS_FILE=/run/secrets/fcm-service-account.json
```

Пуши о матчах уходят только болельщикам играющих клубов (`Audience.fans_of`): для проверки на
своём телефоне — выбрать любимым клуб из ближайшего матча.

### Медиа стенда

Фото, логотипы и формы собраны вручную и лежат вне git (§11). Источник правды — `backend/media/`
на машине разработчика; `seed_mock_media` НЕ звать — он затирает собранное. На VPS файлы лежат в
`deploy/media/` (вне git), nginx отдаёт их по `/media/` (`deploy/nginx/qfl.conf`):

```bash
# С Mac, через IAP (каталог `mock/` целиком: players, teams, kits):
tar -C backend/media -czf /tmp/stand-media.tgz mock
gcloud compute scp /tmp/stand-media.tgz <vm>:/tmp/ --tunnel-through-iap
# На VPS, из корня репозитория:
mkdir -p deploy/media && tar -C deploy/media -xzf /tmp/stand-media.tgz
curl -sI https://qflkz.xyz/media/mock/kits/<id>.png -H "X-QFL-Client: <ключ>"   # 200, image/png
```

### Раскладка и сверка

```bash
# Бэкап ДО раскладки — она стирает туры 1–2 (AC-6.3). Не через `make deploy-*`: те зовут
# `run --rm web`, второй контейнер на 1 ГБ RAM не помещается. У `create_backup`, `verify_backup`
# и `shell` системные проверки выключены — флага `--skip-checks` у них нет, у остальных он нужен:
docker exec qfl-worker-1 python manage.py create_backup && docker exec qfl-worker-1 python manage.py verify_backup
docker exec qfl-worker-1 python manage.py setup_replay_stand --round-1-start <ISO> --speed 6 --skip-checks
docker exec qfl-worker-1 python manage.py setup_replay_schedule --fast --skip-checks
# Формы клубов: раскладка их не ставит (на чистой базе поле — в цветных блоках). Ссылки
# проставляет `seed_team_kit_images`; файлы он копирует в MEDIA_ROOT контейнера, а отдаёт их
# nginx из `deploy/media/` — те же PNG, что приехали архивом выше:
docker exec qfl-worker-1 sh -c 'rm -rf /tmp/kits && mkdir -p /tmp/kits'   # повторная раскладка не вложит kits/kits
docker cp deploy/media/mock/kits/. qfl-worker-1:/tmp/kits/
docker exec qfl-worker-1 python manage.py seed_team_kit_images --source /tmp/kits --skip-checks
# После тура — СНАЧАЛА штатное расписание (ускоренное и без матчей держит очередь у порога
# алерта), отдельной командой; потом якорь (0 расхождений) — он идёт минуты, поэтому в фоне:
docker exec qfl-worker-1 python manage.py setup_replay_schedule --normal --skip-checks
nohup docker exec qfl-worker-1 python -m scripts.verify_fantasy_round --round 1 > ~/anchor.log 2>&1 &
```

Пересоздавать контейнеры посреди тура — только если иначе никак: пока worker поднимается, beat
копит задачи, и на e2-micro это алерт очереди и минуты 504 (сухой прогон 2026-10-09). nginx
разрешает имя `web` на каждый запрос (`resolver` в `qfl.conf`), так что пересоздание одного `web`
больше не даёт 502.

Правка `deploy/nginx/qfl.conf` после `git pull` доходит до nginx только пересозданием:
`up -d --no-deps --force-recreate nginx`. Файл смонтирован одиночным bind-mount, то есть по inode,
а `git pull` пишет новый файл — контейнер видит старый, и `nginx -s reload` перечитывает его же
(`nginx -T | grep resolver` — пусто). Просто `up -d` nginx не трогает: в compose ничего не менялось.

```bash
# Медленная задача — по логу worker (сумма и максимум за 10 минут):
docker logs qfl-worker-1 --since 10m 2>&1 | grep -oE "Task [a-z_.]+\[[^]]+\] succeeded in [0-9.]+s" \
  | sed -E 's/Task ([a-z_.]+)\[[^]]+\] succeeded in ([0-9.]+)s/\1 \2/' \
  | awk '{n[$1]++; t[$1]+=$2; if($2>m[$1])m[$1]=$2} END {for(k in n) printf "%-40s %3d %7.1fs %6.1fs\n", k, n[k], t[k], m[k]}' | sort -k3 -rn
```

После каждого `setup_replay_stand --restart` — сбросить кеш приложения на устройствах: экран
сначала рисует кеш устройства (§3.4) с результатом прошлого прогона. Android — «Очистить
данные» в настройках приложения. На iOS такой кнопки нет («Сгрузить приложение» данные
сохраняет, выход из аккаунта стирает только токены) — удалить приложение и поставить заново;
на сухом прогоне без переустановки хватает обновления свайпом на каждом экране.

### Закрыть стенд от посторонних (AC-6.4)

Приложение не проходит ни basic-auth, ни Cloudflare Access, поэтому `/api/` и `/media/`
закрыты заголовком `X-QFL-Client`, который шлют только сборки с `QFL_CLIENT_KEY`. Это замок от
случайного посетителя и поисковика, не защита от того, кто разберёт сборку.

Cloudflare → Security → WAF → Custom rules → `stand-client-key`, действие Block:

```
(starts_with(http.request.uri.path, "/api/") or starts_with(http.request.uri.path, "/media/")
 or starts_with(http.request.uri.path, "/admin/"))
and not any(http.request.headers["x-qfl-client"][*] eq "<ключ>")
```

`/admin/` закрыт тем же правилом: браузер добавляет `X-QFL-Client` расширением (ModHeader с
фильтром на `qflkz.xyz`), дальше — обычный вход Django. Cloudflare Access не взят: Zero Trust даже
на Free требует карту. `/static/` открыт — это статика админки, без неё страница входа без стилей.

```bash
curl -s -o /dev/null -w '%{http_code}\n' https://qflkz.xyz/api/v1/config/               # 403
curl -s -o /dev/null -w '%{http_code}\n' https://qflkz.xyz/api/v1/config/ -H "X-QFL-Client: <ключ>"  # 200
curl -s -o /dev/null -w '%{http_code}\n' https://qflkz.xyz/admin/                        # 403
```

