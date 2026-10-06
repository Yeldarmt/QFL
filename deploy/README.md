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

## Что НЕ входит в этап 1 (сознательно)

- **TLS** — на Cloudflare, этап 2 этой же недели. До него сайт отвечает 301 на несуществующий
  HTTPS на каждый запрос (`SECURE_SSL_REDIRECT=True` уже включён в `config/settings/prod.py`,
  честно) — это ожидаемое временное состояние, не баг. Смок-тест этапа 1 — не «страница
  открылась в браузере», а «301 с `Location: https://...` пришёл», см. ниже.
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
cp .env.prod.example .env.prod
# Заполнить .env.prod: DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS, POSTGRES_USER/PASSWORD,
# QFL_MEDIA_S3_ACCESS_KEY/SECRET_KEY/BUCKET (минимум — для подъёма; SMS/push/Sentry можно
# донастроить после первого смок-теста).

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
# ↑ Работает как есть, когда QFL_SMS_PROVIDER — настоящий зарегистрированный поставщик.
# До этого (см. «Боевой SMS-провайдер» выше) эти же команды падают на проверках Django —
# для проверки ИНФРАСТРУКТУРЫ без ожидания SMS-тикета звать `manage.py migrate`/
# `collectstatic` напрямую с `--skip-checks`, не через `make deploy-*`.
```

## Проверка (критерии приёмки этапа 1, см. `STAGES.md`)

```bash
# 1. Процесс поднялся, гейты guards.py не сработали (иначе `web` в рестарт-цикле):
docker compose --env-file .env.prod -f docker-compose.yml -f docker-compose.prod.yml ps

# 2. Запрос доходит до Django через nginx (301 на HTTPS — ожидаемо до этапа 2, см. выше):
curl -sI -H "Host: <ваш-домен>" http://localhost/ | head -5
# Ожидается: HTTP/1.1 301 ... Location: https://<ваш-домен>/...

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
