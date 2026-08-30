# Dead code — QFL-W4, этап 5 «Трансферы и фишки»

База сравнения: `git diff 323eea9` в рабочем дереве + неотслеживаемые
`backend/apps/fantasy/transfers.py`, `backend/apps/fantasy/migrations/0005_fantasytransfer_unique_per_round.py`,
`backend/tests/test_fantasy_transfers.py`.

Изменённые/добавленные файлы: `admin.py`, `lineup.py`, `models.py`, `recalculation.py`,
`schedule.py`, `transfers.py` (новый), миграция `0005` (новая), `test_fantasy_lineup.py`,
`test_fantasy_recalculation.py`, `test_fantasy_transfers.py` (новый).

## Находки

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | Докстринг `lock_fantasy_round` упоминает старое имя `assert_round_open` | `backend/apps/fantasy/tasks.py:75` | Этап 5 перенёс функцию из свободной `lineup.assert_round_open` в метод `FantasyRound.assert_open()` (диф `lineup.py`/`models.py`); `tasks.py` в этот диф не попал и не был обновлён — докстринг теперь ссылается на символ, которого в коде больше нет | `grep -rn "assert_round_open"` по всему репо: единственное вхождение — этот докстринг; в коде и тестах везде уже `assert_open()` / `FantasyRound.assert_open` | высокая |

Это не мёртвый код (ничего не осиротело функционально — сама проверка на месте, работает
через `fantasy_round.assert_open()`), а стале-ссылка в комментарии на переименованный
символ. Включаю по прямому указанию задачи проверить именно этот перенос. Правка
тривиальна: заменить `` `assert_round_open` `` на `` `FantasyRound.assert_open` `` в
докстринге.

Больше находок нет: **0 пунктов на удаление** в строгом смысле (осиротевшие символы/файлы/
недостижимый код/ключи локалей/ассеты).

## Проверено и не осиротело (специфика переноса символов)

- `assert_round_open` / `RoundLockedError` (были в `lineup.py`) — grep по всему репо:
  старое имя `assert_round_open` как *вызов* нигде не осталось (только докстринг, см.
  находку 1); `RoundLockedError` теперь класс в `apps/fantasy/models.py`, импортируется в
  `test_fantasy_lineup.py` и `test_fantasy_transfers.py` из `apps.fantasy.models` — оба уже
  на новом месте. В `lineup.py` определения `assert_round_open`/`RoundLockedError` удалены
  диффом и не осталось второго определения-дубликата.
- `from django.utils import timezone` в `lineup.py` — удалён диффом (использовался только
  внутри старого `assert_round_open`); `grep -n "timezone" backend/apps/fantasy/lineup.py`
  — 0 совпадений после удаления, повторного использования в файле нет. Подтверждено также
  `ruff check` (0 замечаний, включая F401 unused-import).
- Инлайн-запрос «предыдущий тур по дедлайну» в `lineup.carry_over_squads` — заменён вызовом
  `fantasy_round.previous_in_series()` (новый метод в `models.py`, идентичный запрос
  `deadline_at__lt` + `order_by("-deadline_at").first()`). `grep -rn "deadline_at__lt"` по
  репо — единственное определение осталось в `models.py` (само тело метода), второй копии
  запроса нигде нет.
- `docstring` `lineup.carry_over_squads` — переписан, ссылается на `previous_in_series`, а
  не на инлайн-объяснение; проверено чтением диффа, актуален.
- `ruff check` на все изменённые/новые файлы приложения `fantasy` — `All checks passed!`
  (внутри контейнера `web`), unused imports/переменных нет.

## Под вопросом

Нет пунктов, оставшихся неподтверждёнными за разумное время — всё, что вызывало сомнение,
удалось проверить grep'ом по всему репозиторию (не только `backend/apps/fantasy/`) и
дочитыванием вызывающего кода.

## Осознанно оставлено

- `transfers.play_chip`, `transfers.cancel_chip` — не вызываются из production-кода этапа 5
  (только из `test_fantasy_transfers.py`), но это заявленные точки входа для эндпоинтов
  недели 5 (§10, неделя 5 — розыгрыш фишек с экрана), покрыты тестами приёмки этапа —
  не мёртвый код, а API «на вырост» по прямому указанию задачи.
- `transfers.series_rounds`, `transfers.chip_of_round`, `transfers.free_transfers_by_team`,
  `transfers.price_transfers`, константы `FREE_TRANSFERS_PER_ROUND`/`FREE_TRANSFERS_CAP`/
  `WILDCARD_MIN_ROUNDS` — публичные модульные символы без внешних вызовов, но используются
  друг из друга внутри `transfers.py` (проверено `grep -n` по самому файлу: каждый вызывается
  минимум один раз в соседней функции модуля) — обычные внутренние строительные блоки
  модуля, не сироты.
- `FantasyRoundScore.transfer_cost`, `FantasyTeam.free_transfers`, `FantasyTeam.chips_used` —
  поля существовали до этого дифа (не добавлены этапом 5, миграции для них в этом дифе нет,
  только для `FantasyTransfer.*` constraints) — вне области проверки «осиротело из-за этого
  дифа».
- Записи `assert_round_open`/`RoundLockedError` в `.claude/tasks/QFL-W4/STAGES.md` и в
  `.claude/tasks/QFL-W4/checks/stage-4-dead-code.md` — исторический журнал предыдущих
  этапов, описывающий сам факт переноса; не код и не докстринг, который вводит читателя в
  заблуждение о текущем API — не трогаю.

## Итог

0 удалить (строгий dead code) / 1 под вопросом-не-совсем-dead-code (стале-ссылка в
докстринге `tasks.py` на переименованный символ, тривиально исправимо) / 0 неподтверждённых.
