# pro-review — этап 6 (кодовая часть), 2026-10-09

База: `dd9d0df` против рабочего дерева. Вердикт чекера: Request changes (🟠1 🟡3 ⚪1, отброшено им при перепроверке 4).

| # | Sev | Где | Находка | Исход |
|---|---|---|---|---|
| 1 | 🟠 | `config/celery.py` | `worker_init`/`beat_init`: `Signal.send` celery 5.5.3 ловит `Exception` обработчика и пишет в лог — гард не останавливал worker/beat | подтверждено по исходнику; починено: `SystemExit(1)` + причина в stderr; тест `test_worker_and_beat_exit_on_conflicting_config`; живьём: worker и beat с `mock` на базе стенда — rc=1, с env стенда — `ready` |
| 2 | 🟡 | `apps/providers/replay_stand.py` | условия флагов дублируют `replay_stand_refusal` | починено: общий `_stand_flags()` |
| 3 | 🟡 | `config/wsgi.py` | в dev `runserver` с `mock` на базе стенда текст про `.env.prod` сбивает | починено: в сообщении — и VPS, и локальный `.env` |
| 4 | 🟡 | `deploy/README.md` | `docker cp …/kits` неидемпотентен (`/tmp/kits/kits`) | починено: `rm -rf && mkdir`, копирование `kits/.` |
| 5 | ⚪ | `scripts/verify_fantasy_round.py` | нет пометки, что серии стенда может не быть | не чинится: `update` по пустому набору безвреден |

Подтверждено чекером без замечаний: транзакционность якоря (`.update` внутри `atomic` + `RollbackError`), полнота `X-QFL-Client` (Dio, `Image.network` ×3, `precacheImage`), выражение WAF, nginx `/media/` ↔ том, gunicorn, `setup_stadium_names`.

AC: AC-6.5 ✅ после фикса (тест + живой старт), AC-6.6 ✅, AC-6.4 код ✅ (живьём — user-review), якорь ✅.
