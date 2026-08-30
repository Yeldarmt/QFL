# QFL-W4, этап 1 — pro-review

База сравнения: `git diff 135c234` (рабочее дерево, этап не закоммичен) + новые файлы из `git status`.
Файлы: `backend/apps/fantasy/{models.py,rules.py,admin.py}`,
`backend/apps/fantasy/management/commands/setup_scoring_rules.py`,
`backend/apps/fantasy/migrations/0001_initial.py`, `backend/tests/test_fantasy_models.py`,
`backend/apps/providers/capabilities.py`, `backend/tests/test_providers.py`.

Проектного скилла `.claude/skills/pro-review/SKILL.md` в репо нет → рубрика A (`CLAUDE.md`) + рубрика B (senior best practices).
Прогнано: `ruff check . && ruff format --check .` — чисто; `mypy .` — 0 ошибок (105 файлов);
`makemigrations --check --dry-run` — без изменений; `pytest` — 249 passed (baseline этапа 1: 231, +18 новых тестов, ровно столько добавлено в `test_fantasy_models.py`); `sqlmigrate fantasy 0001` — констрейнт компилируется в `UNIQUE NULLS NOT DISTINCT`, подтверждено.

## Находки

🟠 major — `backend/apps/fantasy/rules.py:35-50` (REQUIRED_RULES/FORBIDDEN_RULES) — валидатор хардкодит список активных/запрещённых правил под сегодняшний провайдер (kffleague-скрейпер), вместо того чтобы брать его из уже существующего механизма `active_rule_codes`/`inactive_rule_codes`/`RULE_REQUIREMENTS` в `apps/providers/capabilities.py:47-78`, который специально сделан для «правила начисления активируются по возможностям провайдера» (CLAUDE.md, дословно) и уже умеет по `ProviderCapabilities.has_saves` исключать SAVES/PENALTY_SAVED (сейчас `active_rule_codes(KFF_SCRAPER_CAPABILITIES)` и так не включает их, `has_saves=False`). Сейчас `active_rule_codes`/`inactive_rule_codes`/`RULE_REQUIREMENTS` не используются нигде вне тестов (`grep` подтверждает) — дублирующий путь принятия того же решения. Конкретный сценарий: при переключении `QFL_DATA_PROVIDER` на будущий SOTA/КФФ-провайдер (`apps/providers/factory.py`, PROVIDERS) с `has_saves=True`, `active_rule_codes()` включит SAVES/PENALTY_SAVED, но `validate_rules()` всё равно отклонит их через статичный `FORBIDDEN_RULES`, требуя правки кода — что прямо противоречит собственному принципу `factory.py`: «Переключение провайдера — это env-переменная, а не правка кода». Фикс: строить `REQUIRED_RULES`/`FORBIDDEN_RULES` (или сразу набор допустимых кодов в `validate_rules`) через `active_rule_codes(get_provider().capabilities)` / `inactive_rule_codes(...)`, а не статичным перечислением.

⚪ nit — `backend/apps/fantasy/models.py:75-77` — `ScoringRules.series` сделан `OneToOneField` без forward-поля на `FantasySeries` (осознанное решение, докстрока обоснованна). Побочный эффект: `series.scoring_rules` до создания `ScoringRules` бросает `ScoringRules.DoesNotExist`, а не возвращает `None`, как подразумевал бы `scoring_rules FK` из §6.2. Не баг этого этапа (правила читаются только через `ScoringRules.objects.filter(...)` в тестах и команде), но движку очков этапа 2 нужно помнить `getattr(series, "scoring_rules", None)`, а не голое обращение к атрибуту.

⚪ nit — `backend/apps/fantasy/models.py:210-212` — имя констрейнта `fantasyteam_budget_signed` для правила «бюджет не может быть отрицательным» плохо читается (подразумевает что-то про знак числа, а не про запрет отрицательного значения); `fantasyteam_budget_not_negative` было бы самодокументируемым. Косметика.

⚪ nit — план этапа (`STAGES.md`) предписывал переиспользовать эталон `StandingZone` целиком — «идемпотентная команда + дата-миграция», по факту сделана только команда, дата-миграции для `ScoringRules` на существующих инсталляциях нет. Влияние нулевое (`fantasy` — новое приложение, живых инсталляций с сериями без правил ещё не существует), поэтому не блокирует, но стоит знать, что часть переиспользуемого паттерна опущена.

## Проверено адверсариально
- Мутуальный FK `FantasySeries ↔ ScoringRules` из §6.2 vs выбранная односторонняя связь: подтверждено, что пара взаимных FK в Django требует null=True с одной стороны и не защищает от рассинхрона «серия A ссылается на правила серии B» — обоснование в докстроке корректно, находка не заводится.
- `nulls_distinct=False` на `FantasyPointsEntry` — проверено `sqlmigrate`, реально компилируется в `UNIQUE NULLS NOT DISTINCT` (Postgres 16 поддерживает), без него две строки с `event=NULL` (минуты, сухой матч, пропущенные) прошли бы дедуп-констрейнт дважды — подтверждено логически и синтаксисом SQL.
- Модели §6.2 (11 штук) все на месте с перечисленными в ТЗ полями; 12-я модель `FantasyRoundMatch` — задокументированное намеренное дополнение под перенесённые матчи (4 случая, проверено решениями в STAGES.md), не нарушает критерий «одиннадцать моделей... созданы».
- «Коэффициенты только в БД» — числовые правила есть только в `setup_scoring_rules.DEFAULT_RULES` (данные команды заполнения) и тестах; в `models.py`/`rules.py`/`admin.py` числовых коэффициентов начисления нет — подтверждено grep.
- Критерий «команда запущена трижды — набор не меняется»: код читается как idempotent (create при отсутствии, skip без `--overwrite`), тестами `test_setup_command_is_idempotent`/`test_setup_command_keeps_admin_edits` покрыт; проверено логикой `handle()`.
- Ограничение на состав (15 игроков, лимиты по позиции/клубу) сознательно не выражено `CheckConstraint` — технически обоснованно (построчный `CheckConstraint` физически не может проверить агрегат по набору строк без триггера), докстрока это объясняет корректно; отложено на сервис — не заводится как находка для этого этапа.
- Бизнес-логики во вьюхах/админке нет: `admin.py` содержит только `ModelAdmin`/`ReadOnlyAdmin` конфигурацию и `select_related`, вычислений начисления там нет.

## Сводка
- 🔴 critical: 0
- 🟠 major: 1
- 🟡 minor: 0
- ⚪ nit: 3

**Вердикт: Approve with comments** — major-находка про хардкод активных правил вместо `active_rule_codes()` стоит поправить до или сразу после этапа 2 (где движок начисления реально начнёт читать активные правила), но не блокирует закрытие этапа 1: миграции, ограничения БД, идемпотентность команды и критерии приёмки этапа выполнены, ruff/mypy/pytest чистые.

Проверено: полный дифф этапа (models.py, rules.py, admin.py, migrations/0001_initial.py, management-команда, тесты fantasy и providers) прочитан целиком; ruff/mypy/makemigrations --check/pytest прогнаны в контейнере `web`; `sqlmigrate` для проверки `NULLS NOT DISTINCT`; сверка с §6.2 и §4.2 ТЗ (`~/Desktop/QFL_TZ_v3_final.md`) и с STAGES.md/DESIGN-QUESTIONS.md решениями заказчика от 2026-08-30; grep на хардкод коэффициентов и на использование `active_rule_codes`/`RULE_REQUIREMENTS` по всему backend.
