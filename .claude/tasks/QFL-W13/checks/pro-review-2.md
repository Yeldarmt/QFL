# pro-review — QFL-W13, этап 2 «Cloudflare перед nginx» (stage mode, база HEAD + неотслеживаемые)

Вердикт: Approve with comments. critical 0 / major 0 / minor 3 / nit 3. Отброшено при перепроверке: 5.

Проверка не только чтением: nginx:alpine (1.31.6) поднят локально со стабом web и самоподписанным сертификатом, конфиги этапа смонтированы как в docker-compose.prod.yml.

## Находки
- minor, deploy/README.md (блок AC-2): `curl -sI` шлёт HEAD. Cloudflare на HEAD не всегда кладёт объект в кеш, поэтому на HEAD HIT может не появиться, и проверка даст ложный FAIL. Фикс: `curl -s -o /dev/null -D - https://<домен>/static/...` (GET), дважды.
- minor, deploy/README.md шаг 7: список диапазонов в firewall-правиле снимается один раз, а `make deploy-cf-ips` обновляет только realip. Когда Cloudflare добавит диапазон, firewall его не пустит, и запросы с нового диапазона будут резаться молча. Фикс: в рецепт добавить `gcloud compute firewall-rules update qfl-allow-cloudflare-https --source-ranges=...` и в описание цели deploy-cf-ips написать «обновить и firewall».
- minor, deploy/README.md блок AC-1: спуф-проверка (curl с `CF-Connecting-IP: 6.6.6.6` на IP сервера) после шага 7 не выполняется, потому что 443 закрыт. Эту проверку надо сделать до шага 7 и записать результат. Кроме того, `curl ifconfig.me` может вернуть IPv6, а Cloudflare передаст IPv4 или наоборот. Фикс: использовать `curl -4`/`-6` по факту и пометить порядок «до шага 7».
- nit, deploy/nginx/update-cloudflare-ips.sh:11: `mktemp` создаёт файл с правами 600, и `mv` сохраняет их (в рабочем дереве файл 600). После `make deploy-cf-ips` на VPS это безвредно (root в контейнере читает), но шумит. Фикс: `chmod 644 "$tmp"` перед `mv`.
- nit, update-cloudflare-ips.sh:14: дата в шапке меняется при каждом запуске, и в git появляется диф даже без изменений диапазонов. Можно писать дату только при изменении содержимого.
- nit, deploy/nginx/qfl.conf (80-блок): `return 301 https://$host$request_uri` отражает Host клиента. Вреда нет: отражается только самому отправителю, а в prod на 80 попадают только запросы мимо Cloudflare. Менять не нужно.

## Отброшено
- «`!override` для ports/volumes в docker-compose.prod.yml нужен»: сервиса `nginx` в базовом docker-compose.yml нет (grep), `volumes`/`ports` не сливаются с базовыми, `!override` не нужен.
- «петля с SECURE_SSL_REDIRECT»: прокси шлёт `X-Forwarded-Proto: https` (замерено), `SECURE_PROXY_SSL_HEADER` в prod.py:14 соответствует.
- «пересечение диапазонов CF с docker-мостами 172.16/12»: у CF 172.64.0.0/13, пересечения нет.
- «`http2 on` не поддерживается»: нужен nginx ≥ 1.25.1, `nginx:alpine` его удовлетворяет (HTTP/2 200 замерено).
- Устаревшие утверждения «TLS не подключен / 301 на несуществующий HTTPS»: в docker-compose.prod.yml, qfl.conf, deploy/README.md, .env.prod.example обновлены, остатков в рабочих файлах нет. Упоминания в FEATURE-MAP.md и журнале STAGES.md:322 — историческая запись этапа 1, не трогать.

## Дубли с инвентарём этапа 1
Дублей нет. Расширены существующие файлы (qfl.conf, docker-compose.prod.yml, README, `.env.prod.example`, Makefile); `guards.py` не затронут. Новые файлы (cloudflare-realip.conf, update-cloudflare-ips.sh) аналогов в этапе 1 не имеют.

## Нет в этом дифе (проверено)
POSIX sh: `set -eu`, ошибка curl в присваивании `ranges="$(...)"` завершает скрипт, пустой список и не-CIDR дают exit 1 с сообщением в stderr, `trap` чистит tmp, частичная запись исключена (`mv` только в конце). Падает громко (§11). Для файла правил nginx это правильно.

## AC
- AC-1 — PASS (локально): deploy/nginx/qfl.conf:14 include на уровне http (conf.d) + deploy/nginx/cloudflare-realip.conf:5-27 (`set_real_ip_from` для 22 диапазонов CF, `real_ip_header CF-Connecting-IP`). Замер: запрос из недоверенной сети (172.19.x) с `CF-Connecting-IP: 6.6.6.6` и `X-Forwarded-For: 7.7.7.7` → Django получил `xff=172.19.0.4 real=172.19.0.4` (подмена проигнорирована). Из доверенной сети с `CF-Connecting-IP: 8.8.4.4` → `xff=8.8.4.4`, в access-логе `8.8.4.4 ... "7.7.7.7"` (чужой XFF не пробрасывается, он только в логе); для IPv6 `2001:db8::1` работает так же. `proxy_set_header X-Forwarded-For $remote_addr` (qfl.conf:50) → одна запись; DRF `get_ident` при `NUM_PROXIES=1` берёт `addrs[-1]` = клиент (backend/config/settings/base.py:166, .env.prod.example:71). Живая часть через домен — user-side.
- AC-4 — PASS (локально, самоподписанный сертификат): qfl.conf:19-24 (80 → 301), 26-32 (443 ssl, http2, TLS1.2/1.3), 52-53 X-Forwarded-Proto $scheme. Замер: `https://ng/x` → `HTTP/2 200`; `http://` → `HTTP/1.1 301`; `proto=https` у бэкенда, значит петли с SECURE_SSL_REDIRECT (backend/config/settings/prod.py:13-14) нет. Origin CA и Full(strict) — user-side/дашборд.
- AC-2 — рецепт корректен по логике (deploy/README.md, правила кеша /static/ и Bypass /api/; nginx отдаёт `expires 30d` + `public, immutable`, qfl.conf:39-42), но проверка на HEAD ненадёжна (см. minor 1). Не проверено вживую.
- AC-3 — рецепт корректен (deploy/README.md, блок rate limiting): `/api/v1/rl-check/` не маршрутизируется (backend/config/urls.py:9) — Django 404 до DRF, значит 429 различимо приходит только от CF; 100 запросов/10 с = 600/мин = ×5 от anon 120/min (base.py:183), 200 запросов при `-P 20` укладываются в окно. Не проверено вживую.

Что проверено: полный `git diff HEAD` + два неотслеживаемых файла, локальный прогон nginx (realip/redirect/http2/proto), логика DRF NUM_PROXIES, shell-скрипт, gcloud-рецепт, compose-семантика, поиск устаревших формулировок.
