# Dead code — QFL-W11, этап 2 «Сводка тура — среднее и максимум»

База сравнения: `d95d992` → рабочее дерево (этап не закоммичен, новые файлы untracked).

## Результат: 0 удалить / 0 под вопросом

Осиротевшего кода, образовавшегося из-за этого дифа, не найдено.

## Что проверено

### 1. Переименование виджета `round_summary.dart` → `round_total_card.dart` (`RoundSummary` → `RoundTotalCard`)
- `git status` подтверждает это `git mv` (RM), не copy+delete — история файла сохранена.
- `grep -rn "RoundSummary\b"` по `*.dart` во всём `mobile/` (кроме сгенерированной модели контракта) — 0 живых ссылок на старый класс-виджет; все найденные вхождения `RoundSummary` — это либо архивные записи в `.claude/tasks/QFL-W4|W6|W7/**` (историческая документация прошлых этапов, не код), либо не связанные символы: backend `apps/matches/services.py:23` (`TypedDict RoundSummary`, справочный агрегат туров сезона — другой домен, существовал до этой задачи) и сгенерированная модель контракта `mobile/lib/api/models/round_summary.dart` (см. п.3).
- Оба call-site виджета обновлены в этом же дифе: `mobile/lib/features/fantasy/points_screen.dart` (импорт + `RoundTotalCard(breakdown: breakdown)`) и упоминание в doc-комментарии `mobile/lib/features/share/widgets/share_card.dart` (`RoundTotalCard` вместо `RoundSummary` в тексте комментария).
- Полный текст `round_total_card.dart` прочитан целиком — импорты (`api/export.dart`, `points_format.dart`, `enum_labels.dart`, `app_spacing.dart`, `points_line.dart`, `round_breakdown.dart`, `app_l10n.dart`) все используются в теле файла, недостижимого кода нет.
- ARB-файлы (`mobile/lib/l10n/`) в дифе не тронуты — переименование не меняло текст, ключи локалей не затронуты.

### 2. Новый backend-модуль `backend/apps/fantasy/rounds.py`
- `RoundSummary` (dataclass) — потребители: `backend/apps/fantasy/serializers.py:28` (импорт, используется как generic-параметр `RoundSummarySerializer(serializers.Serializer[RoundSummary])`), `backend/apps/fantasy/views.py` (возврат `round_services.summary_of(...)`), `backend/tests/test_fantasy_round_summary.py` (прямые ассерты на поля).
- `summary_of()` — потребители: `RoundSummaryView.get()` в `views.py`, и напрямую в 5 тестах (`test_team_without_a_result_...`, `test_the_total_carries_...`, `test_half_a_point_rounds_up`, `test_equal_highest_picks_...`, плюс косвенно через API во всех остальных).
- `_average()` (приватная) — вызывается только из `summary_of()` в том же модуле; отдельного потребителя не требует по конвенции модуля (см. соседние `apps/fantasy/*.py`).
- Проверено `grep -rn "RoundSummary\|summary_of" backend/` — других определений/использований нет, коллизий с `apps/matches/services.py:RoundSummary` (другой класс, другой домен — свод туров сезона для дедлайнов) не возникает благодаря разным модулям импорта.

### 3. `views.py` / `serializers.py` / `urls.py` — не осталось ли что-то без потребителя
- `git diff --stat` по этим трём файлам показывает только добавления (63 insertions, 0 deletions) — стадия не удаляла и не переписывала существующий код, значит осиротить она могла только то, что сама добавила.
- `RoundSummaryView` — подключена в `urls.py` (`rounds/<int:round>/summary/`, name=`fantasy-round-summary`).
- `RoundSummarySerializer` — используется только в `RoundSummaryView.get()`; `TeamRefSerializer`, на который он ссылается (`highest_team`), — существующий класс до этой задачи (коммит `df8a348`, недели 10), у него уже было два потребителя (`RoundPointsSerializer`, `MyTeamSerializer`) — новый третий потребитель не создаёт и не устраняет орфанов.

### 4. Сгенерированные файлы контракта — не в скоупе
- `docs/openapi.yaml`, `mobile/lib/api/clients/v1_client.dart`, `mobile/lib/api/export.dart`, `mobile/lib/api/models/round_summary.dart` — генераты `make gen-api`, по условию задачи не проверяются на осиротелость.

## Осознанно оставлено

- **`mobile/lib/api/models/round_summary.dart` (модель контракта) и метод `v1FantasyRoundsSummaryRetrieve` в сгенерированном `v1_client.dart` пока не вызываются из прикладного mobile-кода** — не мёртвый код: по `STAGES.md` этап 2 — backend-only (`Контексты: mobile (этапы 1, 3) · backend (этап 2)`), потребление на «доме фэнтези» (тройка Average — Points — Highest, снимок `17.17.39.jpg`) запланировано на этап 3. Регенерация клиента в этом PR — по правилу CLAUDE.md §11 («изменил сериализатор — перегенерировал клиент в том же PR»), а не преждевременный неиспользуемый код.
- **`apps/matches/services.py:RoundSummary` (`TypedDict`) и `rounds_summary()`** — одноимённый, но не связанный символ другого домена (свод туров сезона для дедлайнов, существовал до этапа); совпадение имени с новым `apps/fantasy/rounds.py:RoundSummary` не создаёт мёртвого кода ни в одном из модулей.
- **Упоминания `RoundSummary` / `round_summary.dart` в `.claude/tasks/QFL-W4|W6|W7/**`** — историческая документация прошлых этапов (FEATURE-MAP, STAGES-ARCHIVE, checks), фиксирует состояние на момент своего этапа; переписывать архив задним числом не входит в мандат.

## Под вопросом

Нет пунктов под вопросом — все находки по переименованию и новому модулю подтверждены грепом по всему монорепо (`mobile/`, `backend/`, `.claude/`), без встреченных динамических путей/строковых ключей к этим символам.
