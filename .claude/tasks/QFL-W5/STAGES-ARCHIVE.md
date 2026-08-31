# QFL-W5 — полные записи закрытых этапов

STAGES.md читается каждой сессией, поэтому там остаётся только активное.
Здесь — этапы целиком, как они были на момент закрытия.

### Этап 1: Мост доменных ошибок и каркас `/api/v1/fantasy/`  [status: done]  `logic-only`  `a271f52`
Что есть (из FEATURE-MAP): справочный HTTP-слой как образец (`config/query_params.py`,
`config/pagination.py`, `config/api_urls.py`); движок фэнтези целиком; `EXCEPTION_HANDLER` не задан.
Итог: реализовано, чекеры пройдены, см. `checks/stage-1-{pro-review,i18n-sweep,metrics-baseline}.md`.
Что сделано:
- Глобальный `EXCEPTION_HANDLER`: `RoundLockedError`, `FormationError`, `ChipError` → 400 в едином
  конверте `{code, detail, fields}` (решение kickoff). Сегодня они наследуют
  `django.core.exceptions.ValidationError`, которого DRF не знает, и дают 500.
- Конверт распространяется и на справочную часть: ошибки `query_params` получают
  `code: invalid_parameter` и уезжают в `fields`. Форма ошибки описывается в схеме компонентом
  `ApiError` — Dart получает типизированную модель, а не разбор `Map` вручную.
- Машинные коды у исключений (`round_locked`, `formation_invalid`, `chip_spent`, …) — базовый класс
  `FantasyError(ValidationError)` с атрибутом `code` в новом `apps/fantasy/errors.py`; три
  существующих класса остаются на своих местах и лишь меняют базу. Русский текст остаётся для
  админки и логов; клиент подписывает по коду из ARB — то же правило, по которому API не отдаёт
  `get_*_display()`.
- `apps/fantasy/urls.py`, подключение в `config/api_urls.py`, первый эндпоинт
  `GET /fantasy/series/current/` — публичный (§4.5: аккаунт спрашивается на входе в фэнтези, а
  витрину серии смотрят до регистрации). Отдаёт серию, `wildcard_available` и вложенный
  `current_round` с дедлайном и статусом (решение kickoff).
- «Текущий тур серии» считается **по дедлайну, а не по номеру** (свойство календаря, зафиксированное
  на W4) и живёт функцией в `fantasy/schedule.py`, не во вьюхе (§11).
Переиспользовать: `config/query_params.py`, `NullAwareSchemaMixin`, форма тестов
`tests/test_api_contract.py` + `tests/test_api_reference.py`.
Критерии приёмки:
- WHEN состав отправляется на тур с прошедшим дедлайном THEN ответ 400 с кодом `round_locked`, а не 500
- WHEN сервис бросает `FormationError` THEN тело ответа содержит стабильный машинный код и не содержит трейсбека
- WHEN исключение не доменное (`IntegrityError`, `KeyError`) THEN поведение прежнее — 500, ошибка не глушится
- WHEN серии со статусом `active` нет THEN `/fantasy/series/current/` отвечает 404, а не пустым объектом
- WHEN активных серий несколько THEN выбор детерминирован (порядок задан выборкой) и не зависит от порядка вставки строк
- WHEN нечисловой `?season=` передан справочному эндпоинту THEN тело ответа — тот же конверт `{code, detail, fields}`, что у ошибок фэнтези
- WHEN `/fantasy/series/current/` запрошен без токена THEN 200: витрина серии публична
- WHEN у серии не осталось открытых туров THEN `current_round` приходит `null`, а не последним по номеру
- WHEN схема выгружена THEN `docs/openapi.yaml` содержит новый путь, компонент `ApiError` и CI-диф проходит
Пайплайн:
- [x] kickoff (/stage-kickoff) — две развилки контракта закрыты пользователем
- [x] metrics-baseline → `checks/stage-1-metrics-baseline.md` (23 запроса на 11 эндпоинтов, 340 тестов)
- [x] implement
- [ ] figma-compare [skip: дизайн-источника нет]
- [ ] devtools-verify [skip: UI неделя не добавляет]
- [ ] pro-review
- [ ] dead-code [skip: ничего не удаляется]
- [ ] i18n-sweep (**активен**: неделя впервые заводит пользовательский текст ошибок — проверить, что наружу идёт код, а не русская строка)
- [ ] deps-audit [skip: манифест не тронут]
- [x] gen-api: контракт +169 строк, **ни одного удаления**; клиент прирос пятью моделями,
      ни один существующий метод не изменился; `flutter analyze` чист, 175 тестов зелёные
- [ ] user-review
- [x] commit: `a271f52` QFL-W5: доменные ошибки движка отдаются кодом 400, а не 500
