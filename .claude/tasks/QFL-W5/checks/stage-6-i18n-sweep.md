# i18n-sweep — QFL-W5, этап 6 «Админка — ручная корректировка очков с логом»

База сравнения: рабочее дерево vs `HEAD` (409a352), включая untracked.
Механизм i18n (из `.claude/pipeline.config.md`): mobile ARB `mobile/lib/l10n/arb/` (kk/ru/en,
казахский по умолчанию) — подписи собирает Flutter по машинным кодам; backend отдаёт коды, не
подписи; явные поля `name_kk/name_ru/name_en` для сущностей — здесь не применимо (это не
справочная сущность). Русский текст в Django admin (verbose_name, help_text, тексты форм,
докстроки) — конвенция проекта, не находка.

## Область проверки

- `backend/apps/fantasy/adjustments.py` (новый)
- `backend/apps/fantasy/models.py` (диф: `FantasyRoundScore.adjustment`, `FantasyPointsAdjustment`)
- `backend/apps/fantasy/serializers.py` (диф: `PointsAdjustmentSerializer`, `RoundPointsSerializer.get_adjustment`)
- `backend/apps/fantasy/recalculation.py` (диф: `apply_adjustments`, `_write_scores`, `_team_scores`)
- `backend/apps/fantasy/admin.py` (диф: `FantasyPointsAdjustmentAdmin`)
- `backend/apps/accounts/admin.py` (новый)
- `docs/openapi.yaml` (диф: схема `PointsAdjustment`, поле `adjustment` в `RoundPoints`)
- `mobile/lib/api/models/points_adjustment.dart`, `round_points.dart`, `export.dart` (сгенерированы)
- `backend/scripts/verify_fantasy_round.py` (диф: докстрока)
- Тесты: `backend/tests/test_fantasy_adjustments.py`, `test_accounts_admin.py`,
  `test_fantasy_points_api.py`, `test_fantasy_leagues_api.py`, `test_fantasy_recalculation.py`
- ARB-словари: `mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb` — смотрены отдельно от кода

Вне области: остальные этапы недели 5 (уже прошли свой i18n-sweep), сама Django admin UI
(русскоязычная по конвенции проекта, `figma-compare`/`devtools-verify` на этом этапе `skip`).

## Главный вопрос этапа: не утекает ли к клиенту русский текст

**Не утекает.** Проверено по трём пунктам из брифа:

1. **`FantasyPointsAdjustment.comment` не попадает ни в один ответ API и ни в одну схему.**
   `PointsAdjustmentSerializer` (`backend/apps/fantasy/serializers.py:240-256`) объявляет ровно
   два поля — `code`, `points`; `comment` в нём нет ни как поле, ни как `source`. В
   `docs/openapi.yaml` схема `PointsAdjustment` (диф, `properties`) содержит только `code` и
   `points`. `FantasyPointsAdjustment` как модель нигде не импортируется во `views.py` — правку
   читает исключительно `adjustments.active_adjustments()`, которая агрегирует `delta` через
   `.values("team_id").annotate(delta=Sum("delta"))` и `comment` даже не выбирает. Тест
   `test_fantasy_points_api.py::test_manual_adjustment_shows_up_as_its_own_line` явно проверяет
   `assert "comment" not in payload["adjustment"]`. Сгенерированный Dart-класс
   `mobile/lib/api/models/points_adjustment.dart` тоже содержит только `code`/`points`, что
   подтверждает: OpenAPI (источник правды контракта) и клиент синхронны и не содержат утечки.

2. **Сообщения `ValidationError` из `FantasyPointsAdjustment.clean()` достижимы только из формы
   админки.** `clean()` (`models.py`, в диф) заполняет `errors["comment"]`, `errors["delta"]`,
   `errors["round"]` русским текстом и вызывается Django ModelForm через `full_clean()` при
   `POST /admin/fantasy/fantasypointsadjustment/add/` (проверено тестами
   `test_admin_form_refuses_an_empty_comment`, `test_fantasy_adjustments.py::test_empty_comment_is_not_saved`
   вызывает `full_clean()` напрямую в юнит-тесте, не через HTTP API). Ни `views.py`, ни
   `urls.py` приложения `fantasy` не ссылаются на `FantasyPointsAdjustment` — grep по обоим
   файлам не даёт совпадений. Единственный HTTP-путь к модели — Django admin
   (`/admin/fantasy/fantasypointsadjustment/...`), который не часть публичного
   `/api/v1/`-контракта и не смотрится клиентом. Путь до конечного пользователя отсутствует.

3. **`manual_adjustment` — машинный код, не подпись.** `ADJUSTMENT_CODE = "manual_adjustment"`
   (`adjustments.py`) — строковая константа без пробелов и кириллицы, ровно того же вида, что
   существующие `rule_code` начислений и коды отказа лиг. Комментарий в самом `adjustments.py`
   прямо документирует решение: «Подпись к нему клиент берёт из ARB, как и к любому правилу
   начисления». Ключ `manual_adjustment` в ARB-словарях (`app_kk.arb`, `app_ru.arb`, `app_en.arb`)
   действительно отсутствует ни в одном из трёх — это ожидаемо: `STAGES.md` фиксирует его как
   «двадцать четвёртый в долг ARB недели 6» (kickoff-решение от 2026-09-01), поэтому здесь не
   флагуется как находка (см. правило skill: не дублировать зафиксированный долг).

## Находки

Не найдено ни одной строки, попадающей под критерии «хардкод / неполная локаль / динамический
ключ / формат без локали / склейка / плюрализация».

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|---------------------------|
| — | находок нет | — | — | — |

Проверено отдельно и не флагуется:
- Русские `verbose_name`/`verbose_name_plural`/`help_text`/тексты форм и `message_user` в
  `backend/apps/fantasy/admin.py` (`FantasyPointsAdjustmentAdmin`) и
  `backend/apps/accounts/admin.py` (`UserAdmin`) — конвенция проекта: админка русскоязычная,
  не пользовательский экран.
- Докстринги на русском во всех изменённых файлах (`adjustments.py`, `models.py`,
  `recalculation.py`, `serializers.py`) — комментарии/документация, не копия.
- `FantasyPointsAdjustment.__str__` (`f"{sign}{self.delta} команде {self.team_id} за тур
  {self.round_id}"`) — виден только в списке Django admin (`list_display` его не использует
  напрямую, но представление объекта в raw_id виджете и логах — служебный экран), не в API.
- Русский текст в `verify_fantasy_round.py` (докстрока сверочного скрипта) и во всех новых
  тестах (`comment="Гол отменён судейским комитетом."` и т.п.) — тестовые данные и
  внутренний dev-инструмент, не пользовательская копия.
- `Intl`/`toLocaleString`/форматирование дат в этом дифе не встречается — новое поле
  `adjustment` целочисленное, форматирования не требует.
- Динамическая склейка ключей (`t('...' + code)`) в дифе отсутствует — на мобильной стороне
  только сгенерированная DTO-модель, обращения к ARB по коду `manual_adjustment` в этом этапе
  ещё не написаны (экран расшифровки — за пределами этапа 6, бэкенд-only неделя).

## Сводка по языкам

Диф этапа не трогает ARB-файлы напрямую (`git diff --stat` не показывает изменений в
`mobile/lib/l10n/arb/*.arb`). Расхождений между kk/ru/en внутри этого дифа нет, потому что
новых ключей в словари этап не добавлял вовсе — только зарезервировал код `manual_adjustment`
на стороне API. Долг перед ARB (все три языка: kk, ru, en) уже учтён в `STAGES.md` как пункт
недели 6 и не является пропуском этого этапа.

- kk: без изменений, 0 новых ключей (ожидаемый разрыв: `manual_adjustment` в долге W6)
- ru: без изменений, 0 новых ключей (тот же разрыв)
- en: без изменений, 0 новых ключей (тот же разрыв)

## Осознанно не переводится

- **`FantasyPointsAdjustment.comment`** — свободный русский текст администратора. Решение
  kickoff этапа 6 (зафиксировано в `STAGES.md`, 2026-09-01): по аналогии с названием общей лиги
  на этапе 5, это не пользовательская копия, а внутренняя запись службы поддержки, и переводу
  не подлежит в принципе — она никогда не должна достигать клиента ни на одном языке.
- **Тексты Django admin** (`FantasyPointsAdjustmentAdmin`, `UserAdmin`) — по конвенции проекта
  (`pipeline.config.md`: backend — коды, не подписи; локализация справочных данных — явные
  поля) административный интерфейс ведётся на русском и не участвует в i18n-контуре клиента.
- **`manual_adjustment` без подписи в ARB** — известный и уже записанный долг (24-й код,
  неделя 6), не дублируется здесь как находка по прямому указанию задания.
