# pro-review этапа 2 (QFL-W13-anchor), stage mode, база 9db0106..рабочее дерево

Вердикт: Approve with comments. 🔴0 🟠0 🟡0 ⚪2. Отброшено при перепроверке: 3
(дубль с test_fantasy_verification.py / seeded_api; хрупкость `== [один diff]`; жёсткий индекс 1 в контр-тесте).

## Находки
- ⚪1 backend/tests/test_fantasy_hand_anchor.py:10 — докстринг «стоит это пару секунд на тур», замер журнала — 4,9–5,2 с на тест (verify 3,3 + сид 2). Фикс: «несколько секунд на тур».
- ⚪2 backend/scripts/verify_fantasy_round.py:13 — строка рядом с правкой называет якорь `HAND_POINTS`, такой константы нет (есть HAND_POINTS_R1/R2/22 и сводная HAND_ANCHORS). Фикс: заменить на `HAND_ANCHORS` (тест называет верно).

## Перепроверено и отброшено
- Дубль: test_fantasy_verification.py сверяет движок с независимым счётом на синтетических матчах; ручную таблицу не трогает; seeded_api возвращает Client, неиспользуемый здесь — прямой call_command(seed_mock) как в других тестах. Не дубль.
- Контр-тест: искажённое число используется только в check_hand_table (verify:~950), других потребителей HAND_ANCHORS[1] нет, поэтому ровно один diff; monkeypatch.setitem по тому же dict-объекту, откат автоматический.
- Транзакция: verify() сам ничего не коммитит (atomic только в main), pytest-django откатывает.

## AC
- AC-2.1 — PASS — parametrize по ANCHOR_ROUNDS=(1,2), seed_mock + полный verify, assert diffs == [] и hand_players > 0 (tests/test_fantasy_hand_anchor.py:33-40); 3 passed за 17,1 с по прогону оркестратора; pytest целиком в backend.yml без правок (шаг в working-directory backend), pyproject.toml:55-58 подставляет dev-настройки.
- AC-2.2 — PASS — контр-тест искажает число +1 и требует diffs.where == ["ручной расчёт: <имя>"], т.е. расхождение названо по игроку (test_fantasy_hand_anchor.py:43-53; формат where — verify_fantasy_round.py:493).
- AC-2.3 — PASS — main() не вызывается, DJANGO_SETTINGS_MODULE ставит только main() (verify_fantasy_round.py:1057), тест импортирует только HAND_ANCHORS/Report/verify (test_fantasy_hand_anchor.py:15); маркер django_db = тестовая база; сид — локальная фикстура, сети нет; время записано: STAGES.md:132 (17,1 с; 5,2/4,9/5,2).
- AC-2.4 — PASS — обе ссылки `tests/test_fantasy_hand_anchor.py` указывают на существующий файл (fantasy_audit.py:10-11, verify_fantasy_round.py:15-16).
