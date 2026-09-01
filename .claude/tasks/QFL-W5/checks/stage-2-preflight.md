# Этап 2 — преflight и обоснование skip'ов

Дата: 2026-08-31. Контекст этапа: только `backend/`.

## Преflight окружения

| Проверка | Результат |
|---|---|
| Контейнеры (`web`/`worker`/`beat`/`postgres`/`redis`) | подняты |
| Миграции применены, `makemigrations --check` | чисто (`0008_playerprice_club` применена) |
| `ruff check . && ruff format --check .` | 0 (baseline 0) |
| `mypy .` (strict) | 0 ошибок, 131 файл (baseline 0) |
| `pytest` | 385 passed (было 365) |
| `docs/openapi.yaml` | не изменился — этап и правда `logic-only` |

Пункты про `node_modules` ↔ манифест, свежесть `dist`, кэш бандлера и дубли рантайм-зависимостей
к бэкенд-контексту не применимы (Python в контейнере, единая установка из `requirements/`).
Живых фикстур (токен, бронь, ссылка) этап не требует: ни один тест не выходит в сеть.

## Skip'ы чекеров и признак, по которому они сняты

| Чекер | Решение | Признак |
|---|---|---|
| figma-spec / figma-compare | skip | `design_source: none` в `pipeline.config.md`; неделя бэкендовая |
| devtools-verify | skip | HTTP этап не трогает — работа внутри движка, рантайм-риска (SSR, навигация, сторы) нет |
| dead-code | skip | Ничего не удалено. Проверено вручную: `series_positions` держит 3 вызова (`transfers`, `recalculation`, `scoring`), приватного `_last_squad_before` не осталось ни одной ссылки — переименование в публичное имя сирот не создало |
| i18n-sweep | skip | Наружу уходят машинные коды, русский `detail` по решению этапа 1 предназначен админке и логам, а не пользователю. **Хвост на неделю 6:** новые коды (`squad_size`, `squad_bench`, `squad_duplicate`, `squad_scheme`, `player_not_in_series`, `budget_exceeded`, `club_limit`, `round_foreign_series`) требуют подписей в ARB — без них клиент покажет пустую строку |
| deps-audit | skip | Манифест не тронут, бинарных файлов не добавлено |
| ds-parity | skip | UI-компонентов в этапе нет |
| a11y / responsiveness | skip | Чекеры не построены / нет UI |

## Инвентарь прошлых этапов (передан pro-review)

Этап 1 добавил: `config/exceptions.py` (`DomainError`, `qfl_exception_handler`, `API_ERROR`),
`apps/fantasy/errors.py` (`FantasyError`), `apps/fantasy/series.py` (`current_series`,
`current_round`), `apps/fantasy/serializers.py`, `apps/fantasy/views.py` (`SeriesCurrentView`),
`config/schema.py` (`ENUM_NAME_OVERRIDES`). Сверка на дубли — рубрика pro-review.
