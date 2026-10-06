# dead-code, QFL-W13 этап 2 (база HEAD + рабочее дерево)

Итог: 0 удалить / 1 под вопросом.

## Удалить
Нет. Все устаревшие отсылки этапа 1 уже заменены в диффе.

## Под вопросом
| Что | Где | Почему | Как проверено |
|---|---|---|---|
| `proxy_set_header X-Real-IP $remote_addr;` | deploy/nginx/qfl.conf:49 | Никто не читает: Django/DRF берёт IP из `X-Forwarded-For` (NUM_PROXIES), `X-Real-IP` не используется. Пре-существующая строка этапа 1, не осиротела этим дифом (изменился лишь смысл `$remote_addr`) | grep X-Real-IP / X_REAL_IP по backend, deploy, .env*, compose: единственное вхождение — сам конфиг |

## Проверено и чисто (устаревших отсылок нет)
- `$proxy_add_x_forwarded_for`: нет нигде вне исторических W5-артефактов (`.claude/tasks/QFL-W5/checks/*`, заморожены).
- «TLS ещё не подключён» / «301 на несуществующий HTTPS» / «до этапа 2»: grep по репо — в docker-compose.prod.yml, qfl.conf, README, .env.prod.example переписаны; README строка 69 «TLS — закрыт этапом 2» актуальна.
- «поднять NUM_PROXIES до 2»: .env.prod.example переписан на запрет; backend/config/settings/base.py:161-166 нейтрален («за nginx поставить 1»), верно; prod.py (SSL_REDIRECT, PROXY_SSL_HEADER) теперь работает как задумано.
- Новые файлы все имеют ссылки: `cloudflare-realip.conf` (include в qfl.conf + volume в compose + генерится скриптом), `update-cloudflare-ips.sh` (Makefile `deploy-cf-ips`, README), `deploy/certs/` (compose volume, .gitignore, README). Make-цель `deploy-cf-ips` в `.PHONY` и `help` (## комментарий) есть.
- docs/: упоминаний nginx/TLS/Cloudflare, требующих правки, нет (только `docs/openapi.yaml` пример логов).

## Осознанно оставлено
- W5 STAGES/PR/checks с `$proxy_add_x_forwarded_for` и `NUM_PROXIES` — историческая запись закрытой задачи.
- `.env.example` `QFL_NUM_PROXIES=0` — dev без прокси, корректно.
- README «Что НЕ входит в этап 1» — историческая секция этапа 1, с пометкой, что TLS закрыт.
