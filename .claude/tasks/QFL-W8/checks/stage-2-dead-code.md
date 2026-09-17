# Dead code — QFL-W8, этап 2

База сравнения: рабочее дерево (незакоммичено) против `c6ed2bf`.

Область: три замены этапа — `_find_by_name` → `pick_by_name` + тонкий `_find_by_name` в
`backend/apps/ingest/mappers.py`; локальный `match_payloads` в `backend/scripts/audit_assists.py` →
общий в `backend/scripts/probe_source.py`; инлайновый перехватчик алертов в одном тесте →
фикстура `alerts` в `backend/tests/test_ingest_mappers.py`.

## Находки

Осиротевшего кода не найдено. Ничего удалить нельзя.

## Под вопросом

Нет пунктов.

## Осознанно оставлено (проверено — живое)

| # | Что | Где | Почему выглядит подозрительно | Как проверено | Уверенность |
|---|-----|-----|-------------------------------|---------------|-------------|
| 1 | `pick_by_name`, `_find_by_name`, `_normalized_name`, `_NAME_FOLD` | `backend/apps/ingest/mappers.py` | Новые приватные символы рядом с переписанным резолвом — кандидаты на «добавили и забыли» | grep по `backend/`: `pick_by_name` вызывается из `_find_by_name` (mappers.py:455) и из `backend/scripts/audit_assist_names.py:65` (тот самый скрипт замера, упомянутый в докстринге); `_find_by_name` вызывается из `_find_player` (mappers.py:490); `_normalized_name`/`_NAME_FOLD` используются только внутри `pick_by_name`, что и задумано (докстринг: складывание живёт только в сравнении) | высокая |
| 2 | `_assist_claimed`, `_alert_unresolved_assist`, `AlertKind.UNRESOLVED_ASSIST` | `backend/apps/ingest/mappers.py`, `backend/apps/ingest/alerts.py` | Новая ветка алертинга — могла остаться без вызова, если резолв ассистента не дошёл до продакшен-пути | grep: обе функции вызываются в `apply_match_details` (mappers.py:583-584); `AlertKind.UNRESOLVED_ASSIST` — в `alerts.py` (определение) и в трёх тестах `test_ingest_mappers.py` (проверка алерта) | высокая |
| 3 | `match_payloads` в `backend/scripts/probe_source.py` (3-tuple: detail/lineup/events) | `backend/scripts/probe_source.py` | Перенесённая из `audit_assists.py` функция — риск, что перенос не довели до конца и старая копия осталась висеть параллельно | grep по `backend/`: старой копии в `audit_assists.py` больше нет (там же удалены и её приватные импорты `flight`, `json_after`, `BASE_URL`, `fetch` — ни один не остался неиспользуемым в файле); новая версия вызывается из `audit_assists.py:93`, `scripts/audit_minutes.py:82` и `scripts/audit_assist_names.py:48` (оба — untracked-скрипты того же этапа) | высокая |
| 4 | Похожий, но НЕ тот же `match_payloads` (2-tuple: detail/events) в `backend/scripts/audit_event_types.py:28` | `backend/scripts/audit_event_types.py` | Дублирующее имя функции рядом с местом переезда — похоже на забытую старую копию | Файл этим этапом не тронут (нет в диффе `git diff c6ed2bf`), сигнатура другая (2-tuple, без lineup) — самостоятельный пре-существующий скрипт, а не сирота этой задачи; вне области проверки | высокая |
| 5 | `alerts` fixture в `test_ingest_mappers.py` | `backend/tests/test_ingest_mappers.py` | Могли остаться дублирующие инлайн-перехватчики `monkeypatch.setattr(mappers, "send_alert", ...)`, не переведённые на фикстуру | grep по файлу: единственное вхождение `monkeypatch.setattr(mappers, "send_alert", ...)` — внутри самой фикстуры (строка 109); все 7 тестов, использующих алерты (включая новые тесты по ассисту), берут параметр `alerts` из фикстуры — дублей нет | высокая |
| 6 | `_slot()` helper — переехал выше по файлу | `backend/tests/test_ingest_mappers.py` | Перенос функции внутри файла мог оставить старое определение | grep `^def _slot`: одно определение (строка 113); старое (было ближе к концу файла, использовалось в `TestMatchChanges`) удалено этим же дифом — не дубль | высокая |

## Что смотрел

- Полный `git diff c6ed2bf` по всем изменённым/untracked файлам ветки.
- `backend/apps/ingest/mappers.py`: реализуемость новых веток `_find_player` (не осталось недостижимого `if number is None: return None` — заменено на `if number is not None: ...`, хвост не мёртв).
- `backend/apps/providers/dto.py`, `backend/apps/providers/kff/parsers.py`, `backend/apps/matches/models.py`, `backend/apps/ingest/alerts.py` — новые поля/константы (`assist_player_name`, `source_assist_number/name`, `AlertKind.UNRESOLVED_ASSIST`) сквозным grep подтверждены как используемые по всей цепочке DTO → парсер → mapper → модель → тест.
- Untracked-скрипты `backend/scripts/audit_assist_names.py`, `backend/scripts/audit_minutes.py` — оба потребляют перенесённый `match_payloads` и `pick_by_name`, не оставляя их сиротами.
- `ruff`/`python` недоступны в текущем шелл-окружении агента (`command not found`) — проверка велась ручным grep по всему `backend/`, что покрывает целевые символы этапа.

## Итог

0 удалить / 0 под вопросом / 6 осознанно оставлено (все — новый код этапа с подтверждёнными вызовами, не «мёртвый» по сути).
