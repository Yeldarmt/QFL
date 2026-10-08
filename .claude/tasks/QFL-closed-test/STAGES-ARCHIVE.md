# Архив этапов

Полные записи закрытых этапов, перенесённые из STAGES.md.

<!-- перенесено 2026-10-07 -->
### Этап 1: проигрыватель тура — провайдер `replay`  `logic-only`  [status: done]
Что есть (из FEATURE-MAP): `DataProvider` + `factory.PROVIDERS` (`providers/factory.py:14`); протоколы туров 1–2
в `season_2026.json` (составы, 239 событий с `minute/half`); `MockProvider` с подменой полей; у мока нет
«идущего матча» — статус берётся из фикстуры как есть.
Что сделать: `ReplayProvider` (`providers/replay.py`) — поверх фикстур отдаёт матчи туров 1–2 в
состоянии на «виртуальную минуту»: `scheduled` → `live` (1-й тайм) → `halftime` → `live` (2-й) → `finished`;
`minute/half/live_phase` вычисляются; счёт — из событий до текущей минуты; события — нарастающим итогом;
составы — за заданное окно до старта. Время: `virtual = (now − kickoff) × множитель`. Конфигурация
(старт тура, множитель) — источник решается на kickoff (env vs строка в БД, меняемая без рестарта).
Регистрация кода `replay` в `PROVIDERS`, `REPLAY_CAPABILITIES` = `MOCK_CAPABILITIES`.
Переиспользовать: `load_fixtures()`, DTO, `ProviderPageMissingError` для матчей без протокола.
Решения: ingest, движок очков и клиент не меняются — проигрыватель живёт целиком за `DataProvider`.
Конфигурация — строка-синглтон в БД (`apps/providers/models.py`, админка): старт тура 1, старт тура 2 (может быть
пустым — назначается после трансферов), множитель, шаг слота (реальные минуты, 0 = все разом); смена множителя
переякоривает часы без рестарта. Расписание — слоты: различные оригинальные `kickoff_at` тура по порядку →
слот i стартует в `старт тура + i × шаг`. Таймы: 1-й до max(45, последнее событие 1-го тайма), перерыв
15 вирт. мин, 2-й с 46′ до max(90, последнее событие 2-го тайма). `live_phase` непуст после начала:
`first_half`/`halftime`/`second_half`/`full_time`, у перерыва и финала — последние минута и тайм (stage-check:
`ingest/mappers.py:127` не затирает известное пустотой). Расстановка/тренеры/цвета — вместе с составом. Туры 3+
сдвигаются той же дельтой, что тур 2 (до назначения старта тура 2 — дельтой тура 1), не ближе суток к его последнему слоту. Минуты добавленного времени в фикстуре абсолютные (до 49′/99′) — проверено.
Критерии приёмки:
- `AC-1.1` WHEN виртуальное время до старта матча THEN `get_matches` отдаёт `scheduled` без счёта и `get_match_details` — без событий; составы — только с 60 вирт. мин до старта — [verify: pro-review] ✅ pro-review
- `AC-1.2` WHEN виртуальная минута M внутри тайма THEN статус `live`, `minute=M`, `half` верный, события — ровно те, у которых (half, minute) ≤ текущих, счёт равен сумме голов/пенальти/автоголов из них (автогол — сопернику команды события) — [verify: pro-review] ✅ pro-review
- `AC-1.3` WHEN между концом 1-го тайма и +15 вирт. мин THEN `halftime`, `live_phase=halftime`; WHEN вирт. время ≥ конца 2-го тайма THEN `finished` и счёт = счёту фикстуры у всех 16 матчей — [verify: pro-review] ✅ pro-review
- `AC-1.4` WHEN множитель изменён в момент T THEN виртуальная минута любого матча в T до и после смены совпадает (непрерывность), дальше растёт с новым множителем; уже отданные события не исчезают — [verify: pro-review] ✅ pro-review
- `AC-1.5` WHEN полный прогон тура через `apply_match_details` по тикам THEN в базе события и счёт совпадают с загрузкой финального протокола (`seed_mock`), дублей нет — [verify: pro-review] ✅ pro-review
- `AC-1.6` WHEN `QFL_DATA_PROVIDER=replay` и конфигурации нет / множитель ≤ 0 / шаг < 0 / нет старта тура 1 THEN `ImproperlyConfigured` с объяснением, не тихий фолбэк; пустой старт тура 2 — законно: тур 2 `scheduled` без времени не уходит в live — [verify: pro-review] ✅ pro-review
- `AC-1.7` WHEN заданы старт тура и шаг THEN `kickoff_at` матчей тура = старт + индекс слота × шаг, матчи с одинаковым оригинальным временем — в одном слоте, порядок слотов = порядок оригинала; туры 3+ — позже тура 2 — [verify: pro-review] ✅ pro-review
Пайплайн:
- [x] kickoff (2026-10-07; sign-off получен)
- [x] implement
- [x] figma-compare      [skip: logic-only]
- [x] devtools-verify    [skip: logic-only]
- [x] pro-review         Approve with comments → 3 minor починены (`checks/pro-review-1.md`)
- [x] dead-code          [skip: нет признака]
- [x] i18n-sweep         [skip: нет признака]
- [x] deps-audit         [skip: нет признака]
- [x] user-review      (2026-10-07, принят пользователем)
- [x] commit: `QFL-closed-test: проигрыватель тура — повтор протоколов с множителем скорости`

<!-- перенесено 2026-10-08 -->
### Этап 2: стенд под повтор и ускоренное расписание  `logic-only`  [status: done]
Что есть: `seed_mock --fresh` якорится на тур 23 (`stand_calendar.py:35`), туры 1–2 остаются `finished`;
`seed-stand` разыгрывает туры 1–2 соперниками; гард DEBUG у `--fresh` и `seed_fantasy_rivals`; расписание
beat в БД (`setup_ingest_schedule`, `setup_fantasy_schedule`); `DEADLINE_LEAD` = 60 мин.
Что сделать: команда раскладки стенда повтора (рабочее имя `setup_replay_stand`): туры 1–2 загружаются
`scheduled` без счёта/событий со стартом в заданное время, туры серии и цены заводятся, соперники — без
сыгранных туров; расписание под ускорение (`sync_matches`/`sync_live_matches`/пересчёт/заморозка — частоты
под множитель) идемпотентной командой с возвратом к штатному. Гард: работает только при
`QFL_DATA_PROVIDER=replay` и явном флаге стенда, а не по `DEBUG` (на VPS `settings.prod`).
Переиспользовать: `ReplayProvider` этапа 1 (даёт `scheduled`/`kickoff_at` сам — `stand_calendar` не нужен), мапперы ingest, `fantasy.schedule.setup_series_rounds`, `seed_fantasy_prices`, `seed_fantasy_rivals`, `setup_fantasy_phases`/`levels`, `SCHEDULE` из `setup_ingest_schedule`/`setup_fantasy_schedule` (штатные интервалы не дублируются).
Решения: старт тура 2 — из админки (kickoff этапа 1); сохранение `ReplaySettings` с назначенным стартом тура 2 после коммита синкает матчи туров 1–2 и зовёт `setup_series_rounds` — тур серии 2 появляется без shell на VPS. Соперники — да, без сыгранных туров; гард `seed_fantasy_rivals` (`seed_fantasy_rivals.py:355`) пропускает и флаг стенда. Флаг стенда — `QFL_REPLAY_STAND=1`. Ускоренные интервалы фиксированы: live 10 с, календарь 1 мин, таблица 1 мин, пересчёт 1 мин, заморозка 1 мин, напоминания 1 ч. Цены — `seed_fantasy_prices` по турам 1–2, пока они ещё `finished` (в фикстуре сыграны только они; после сброса все встали бы на пол линии и бюджет перестал бы ограничивать). Таблица во время повтора считается из повторённых матчей (`AC-2.7`), а не отдаётся итоговой таблицей фикстуры.
Критерии приёмки:
- `AC-2.1` WHEN команда на чистой базе (или поверх раскладки `seed-stand`) THEN туры 1–2 в базе `scheduled`, без счёта и событий; у тура 1 `kickoff_at` = слоты от `--round-1-start` (в будущем), у тура 2 `kickoff_at` пуст; тур серии 1 заведён с дедлайном = первый матч − 60 мин, тура серии 2 нет; соперники с составами на тур 1 и без очков — [verify: pro-review] ✅ pro-review
- `AC-2.6` WHEN в `ReplaySettings` назначен старт тура 2 и сохранён THEN у матчей тура 2 `kickoff_at` = слоты от старта, тур серии 2 заведён с дедлайном = первый матч − 60 мин; повторное сохранение без смены старта ничего не меняет — [verify: pro-review] ✅ pro-review
- `AC-2.7` WHEN `ReplayProvider.get_standings` до тура 1 / после его финала THEN таблица нулевая / равна таблице по результатам только тура 1 (тот же расчёт, что у фикстуры) — [verify: pro-review] ✅ pro-review
- `AC-2.2` WHEN повторный запуск THEN без дублей, с тем же результатом — [verify: pro-review] ✅ pro-review
- `AC-2.3` WHEN `QFL_DATA_PROVIDER≠replay` или нет флага стенда THEN команда отказывается с объяснением; боевая база не может получить сдвиг — [verify: pro-review] ✅ pro-review
- `AC-2.4` WHEN ускоренное расписание включено и выключено THEN интервалы задач в БД = значения из «Решений», возврат восстанавливает значения `SCHEDULE` штатных команд — [verify: pro-review] ✅ pro-review
- `AC-2.5` WHEN локальный прогон тура 1 ×6 от раскладки до `provisional` THEN заморозка, live, пуши о голах, `provisional` и очки совпадают с якорем `verify_fantasy_round.py --round 1` — [verify: user-review] ✅ user-review (2026-10-08, ×12)
Пайплайн:
- [x] kickoff
- [x] implement
- [x] figma-compare      [skip: logic-only]
- [x] devtools-verify    [skip: logic-only]
- [x] pro-review         (checks/pro-review-2.md)
- [x] dead-code          (checks/dead-code-2.md)
- [x] i18n-sweep         [skip: нет признака]
- [x] deps-audit         [skip: нет признака]
- [x] user-review        (AC-2.5 — локальный прогон тура 1, ×6 → ×12)
- [x] commit: `QFL-closed-test: стенд повтора туров 1–2 и ускоренное расписание` (e31e2bb)
