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

<!-- перенесено 2026-10-08 -->
### Этап 3a: мобильные правки до тестеров — поле состава, переходы из пушей, шапка матча, канал уведомлений  [status: done]
Что есть (всё найдено пользователем на прогоне AC-2.5, 2026-10-08; подробности — «TODO от пользователя»):
1. Поле состава и скамейка (`mobile/lib/features/fantasy/widgets/squad_field.dart`, имя `maxLines: 2` ~:926):
   карточки линии разной высоты при двухстрочной фамилии; одно длинное слово («Мухаметханов») рвётся по буквам;
   на скамейке двухстрочная подпись позиции («Жартылай қорғаушы») сдвигает свою карточку вниз.
2. Переход по пушу (`core/push/push_host.dart:54` → `router.go`; маршрут матча `/matches/:id` вне
   `StatefulShellRoute`, `app_router.dart:241`): экран матча открывается без «назад» и без нижней навигации;
   из баннера в открытом приложении — без составов до ручного обновления (из шторки составы есть).
3. Шапка экрана матча: «дата·время», «минута» и «статус» в одну строку разным кеглем, не по базовой линии —
   во всех статусах (до начала / live / финал); в live без событий текст «события появятся после начала матча».
4. Пуши Android идут в `fcm_fallback_notification_channel` («Miscellaneous», DEFAULT): своего канала нет.
Что сделать: (1) высота карточек линии и подписей скамейки — по самой высокой, слово не рвётся;
(2) матч из пуша открывается поверх оболочки (вкладка «Матчтар»), данные матча перезапрашиваются при переходе;
(3) строка статуса матча — вариант выбрать на kickoff (две строки / в live без времени старта), свой текст
пустых событий для live; (4) свой канал уведомлений с именем из ARB и важностью HIGH (heads-up для голов),
`default_notification_channel_id` в манифесте. Строки — только ARB (kk/ru/en); цвета/отступы — `core/theme/`.
Решения: 2026-10-08 — чинить до тестеров (этап 7), отдельным этапом; расширен до всех мобильных дефектов прогона.
Решения (kickoff 2026-10-08): шапка — две строки во всех статусах (1-я: дата·время `bodySmall` приглушённо; 2-я: статус одним стилем `labelMedium`, в live «минута · статус» цветом primary); матч перезапрашивается при каждом открытии экрана, не только из пуша (keep-alive `matchProvider` отдавал старое и при переходе из списка); переход из пуша = `go(/matches)` + `push(матч)`; два канала Android — `qfl_match` (HIGH: голы, составы, старт, финал) и `qfl_fantasy` (DEFAULT: дедлайн, очки), создаются из Dart через MethodChannel с именами из ARB (без `flutter_local_notifications`, решение 4 kickoff этапа 6), бэкенд кладёт `android.notification.channel_id` по категории пуша; длинное одно слово — `FittedBox.scaleDown` в одну строку, высота ряда — по самой высокой карточке.
Копия: live-пустая лента — kk «Матч жүріп жатыр — оқиғалар болған сәтте осында шығады.» / ru «Матч идёт — события появятся здесь, как только случатся.» / en «The match is on — events will appear here as they happen.»; каналы — kk «Матч оқиғалары» / «Фэнтези», ru «События матчей» / «Фэнтези», en «Match events» / «Fantasy».
Вне этапа: loading / error / offline экрана матча и поля состава — без изменений (существующие стейты).
Критерии приёмки:
- `AC-3a.1` WHEN в линии поля или скамейки хотя бы одна фамилия в две строки THEN все карточки линии одной высоты, верх и низ на одной линии — [verify: user-review — эмулятор, 360 и 412 dp]
- `AC-3a.2` WHEN фамилия — одно слово длиннее ширины карточки THEN оно не рвётся посреди слова (одна строка: ужатие или многоточие) — [verify: user-review]
- `AC-3a.3` WHEN подпись позиции над карточкой скамейки в две строки THEN подписи скамейки одной высоты, карточки начинаются на одной линии — [verify: user-review]
- `AC-3a.4` WHEN виджет-тест линии «Сатанов», «Килама Килама», «Мухаметханов» и скамейки с «Жартылай қорғаушы» на 360 dp THEN высоты карточек (и подписей) равны, «Мухаметханов» в одну строку — [verify: pro-review]
- `AC-3a.5` WHEN тап по пушу о матче (шторка при закрытом приложении и баннер в открытом) THEN открыт экран матча с «назад» и нижней навигацией под ним; «назад» → вкладка «Матчтар», приложение не закрывается — [verify: user-review]
- `AC-3a.6` WHEN переход из баннера «Құрамдар жарияланды» в открытом приложении THEN составы на экране матча без ручного обновления — [verify: user-review]
- `AC-3a.7` WHEN экран матча до начала / в live / после финала THEN под счётом две строки: дата·время (`bodySmall`) и статус одним стилем `labelMedium` (в live — «минута · статус», primary); в live без событий — текст «Матч жүріп жатыр — …», а не «после начала» — [verify: user-review; pro-review по ARB]
- `AC-3a.8` WHEN пуш о матче (гол, составы, старт, финал) приходит на Android THEN канал `qfl_match` с важностью HIGH, пуш фэнтези (дедлайн, очки) — `qfl_fantasy` с DEFAULT; не `fcm_fallback_notification_channel`; имена каналов на языке приложения — [verify: user-review — `adb shell dumpsys notification`]
- `AC-3a.11` WHEN бэкенд собирает FCM-сообщение THEN `android.notification.channel_id` = `qfl_match` для матчевых категорий и `qfl_fantasy` для фэнтези; тест на каждую категорию — [verify: pro-review, pytest]
- `AC-3a.9` WHEN новые строки THEN только в ARB, три локали — [verify: i18n-sweep]
- `AC-3a.10` WHEN `flutter analyze` / `flutter test` THEN 0 issues, тесты ≥ baseline — [verify: pro-review]
Пайплайн: kickoff ✓ · implement ✓ · pro-review ✓ · i18n-sweep ✓ · dead-code ✓ · user-review (эмулятор) ✓ · commit
Исходы: AC-3a.1–3a.3 ✅ user-review (эмулятор, 411 и 360 dp; плюс сбор состава) · AC-3a.4 ✅ pro-review (360 и 412 dp) · AC-3a.5 ✅ user-review (шторка и баннер) · AC-3a.6 ✅ user-review (баннер «Ашу», повторный вход) · AC-3a.7 ✅ pro-review по ARB + user-review (до начала / live / финал, пустая лента live) · AC-3a.8 ✅ user-review (`dumpsys`: `qfl_match`, importance 4; имена из ARB при смене языка) · AC-3a.9 ✅ i18n-sweep · AC-3a.10 ✅ (analyze 0, test 716) · AC-3a.11 ✅ pytest (сборка + проводка в `_send`)
- [ ] commit: `QFL-closed-test: мобильные правки до тестеров — поле, переходы из пушей, шапка матча, каналы уведомлений`

<!-- перенесено 2026-10-08 -->
### Этап 3: отмена события по VAR в админке  `logic-only`  [status: done]
Что есть: `MatchEvent.is_voided/voided_reason`, очки/счёт/пуши его уважают; выставить флаг нечем — ни
ingest, ни админки `MatchEvent` нет; `apply_match_details` событий не удаляет и `is_voided` не трогает.
Что сделать: админка `MatchEvent` (только чтение источниковых полей) с действиями «отменить по VAR» (с
причиной) и «снять отмену»; логика — функцией в `apps/matches/` (не во вьюхе), после — пересчёт затронутых
туров; счёт матча после отмены — решение kickoff (табло источника vs счёт из событий).
Переиспользовать: `recalculate_round`, `round_points_corrected`, `is_voided` в сериализаторе и клиенте.
Решения: 2026-10-07 — пользователь выбрал admin-action (не сценарий в проигрывателе и не снятие пункта).
Решения (kickoff 2026-10-08): счёт матча — табло источника, не трогаем (в сезоне источник правит табло сам, вычет у нас дал бы двойной; на стенде тестер видит зачёркнутый гол при прежнем счёте); отмена — правкой события в админке (редактируемы только флаг и причина, причина обязательна) + действие «снять отмену», после сохранения сразу пересчёт затронутого тура и `notify_recalculated_rounds` (как корректировки), а не ждать beat; событие зафиксированного тура отменять можно — с предупреждением «очки тура зафиксированы, правьте корректировкой» (`AC-3.6`); `AC-3.5` — сначала тест: таблицы лиг уже дают 0 (`leagues.py:243`), а строку итога за тур `_write_scores` стирает (`recalculation.py:326`) — команде с замороженным составом пишется нулевая строка итога.
Критерии приёмки:
- `AC-3.1` WHEN администратор отменяет гол с ассистом с причиной THEN `is_voided=True`, `voided_reason` записан, тур пересчитан сразу, очки автора и ассистента падают ровно на стоимость гола и ассиста (итог состава без игроков соперника — ровно на неё; у защитников и вратаря соперника отмена возвращает сухой матч/пропущенные — проверено на стенде: Alash 59 → 63); пуш `round_points_corrected` уходит, если итог тура уже разослан (`provisional`), в идущем туре — без пуша — [verify: pro-review] ✅ pro-review
- `AC-3.2` WHEN отмену снимают THEN итоги команд равны итогам до отмены, `voided_reason` очищен; в `provisional`-туре — пуш о поправке — [verify: pro-review] ✅ pro-review
- `AC-3.3` WHEN повторный проход ingest/проигрывателя по тому же событию THEN отмена не слетает — [verify: pro-review] ✅ pro-review
- `AC-3.4` WHEN отменённый гол открыт в приложении THEN он показан отменённым — [verify: user-review] ✅ user-review
- `AC-3.5` WHEN у команды в туре ни один игрок не вышел на поле THEN она в общей таблице и мини-лигах с 0 очков на последнем месте, а не выпадает; у неё есть строка `FantasyRoundScore` тура с `total=0` (минус штраф трансферов, если был) и последним местом тура (найдено на прогоне AC-2.5) — [verify: pro-review] ✅ pro-review
- `AC-3.6` WHEN отменяют событие матча зафиксированного (`final`) тура THEN отмена записывается, очки тура не меняются, админка показывает предупреждение «очки тура зафиксированы — правьте корректировкой» — [verify: pro-review] ✅ pro-review
Пайплайн: kickoff · implement · pro-review · user-review · commit (дизайн-чекеры skip)
- [x] commit: `QFL-closed-test: отмена события матча по VAR из админки` (a3bb4be)

<!-- перенесено 2026-10-09 -->
### Этап 4: вход на iOS через Apple и Telegram, бета-сборка  [status: done]
Что есть: на iOS только вход по телефону; кнопки Apple, пакета и entitlement нет (`sign_in_screen.dart:27`);
бэкенд `auth/apple/` готов, а поля `apple_sign_in_enabled` в `/config/` НЕТ (kickoff 2026-10-09: в
`api_views.py:87` только `telegram_sign_in_platforms`) — добавить в этом этапе, `make schema` + `make gen-api`; кнопка Telegram гейтится `QFL_TELEGRAM_PLATFORMS`
(`config_provider.dart:120`), схема `qfl://` в iOS `Info.plist:51` есть; `kz.qfl.qfl`, `DEVELOPMENT_TEAM` не задан.
Что сделать: кнопка Sign in with Apple по `apple_sign_in_enabled` (пакет — проверить дату релиза, §11),
entitlement `com.apple.developer.applesignin`; бета-конфигурация iOS `kz.qfl.qfl.beta` с Team ID друга, не
ломая `kz.qfl.qfl`; Telegram на iOS — регистрация платформы в BotFather (bundle ID + Team ID),
`QFL_TELEGRAM_PLATFORMS=android,ios`, проверка возврата на устройстве; рецепт сборки (dart-define: API,
Sentry, окружение) для Android и iOS; Firebase-приложение и APNs-ключ под beta-ID (конфиги вне git).
Решения: 2026-10-07 — на iOS оба входа, Apple и Telegram, на Team ID друга; тестовые SMS-коды не основной путь.
2026-10-09 kickoff — раздача iOS: TestFlight, внутренние тестеры (пользователи App Store Connect у друга, без Beta Review);
бета-ID: `#include? "Beta.local.xcconfig"` в `ios/Flutter/{Debug,Release}.xcconfig`, сам файл в `.gitignore`
(bundle ID `.beta` + `DEVELOPMENT_TEAM`), в git — `Beta.local.xcconfig.example`; без flavors. Apple — пакет
`sign_in_with_apple` (дата релиза через docs-lookup до кода), за интерфейсом `AppleAuth` по образцу `TelegramAuth`.
Порядок кнопок: телефон сверху (решение W12 — основной способ в РК, `sign_in_screen.dart` `_ExternalSignIn`), под «немесе» Apple → Telegram (App Store 4.8 — Apple не менее заметен, чем другие сторонние; уточнено при implement 2026-10-09 вместо «Apple выше телефона» с kickoff). Копия кнопки (предложение, не из источника):
«Apple арқылы кіру» / «Войти через Apple» / «Sign in with Apple». Telegram на iOS — custom scheme `qfl://telegram-login`
(Option B `telegram_login`), код не меняется. Рецепт сборки — `deploy/README.md`. user-review — свой iPhone + Telegram.
`aps-environment` (W7 final-security minor 6) — в этап: значение через xcconfig (`production` для беты), проверка `codesign`.
Universal Links / App Links — НЕ в этап: AASA на временный Team ID и beta-ID выбрасывается при переезде на аккаунт заказчика (W14).
Критерии приёмки:
- `AC-4.1` WHEN `apple_sign_in_enabled=false` THEN кнопки Apple нет; WHEN `true` на iOS THEN кнопка есть, вход создаёт сессию; WHEN `true` на Android THEN кнопки нет — [verify: user-review + widget-тест] — widget-тесты ✅ (`sign_in_apple_test.dart`), ✅ user-review на iPhone 2026-10-09 (кнопка, глифы kk, Face ID, выключение флагом)
- `AC-4.2` WHEN `QFL_TELEGRAM_PLATFORMS` содержит `ios` THEN на iPhone есть кнопка Telegram, вход и возврат в приложение работают — [verify: user-review] — ✅ user-review 2026-10-09 (приложение Telegram, возврат залогиненным)
- `AC-4.3` WHEN бета-сборка iOS THEN bundle ID `kz.qfl.qfl.beta`, основная конфигурация по-прежнему `kz.qfl.qfl`, Team ID в репозиторий не попал — [verify: pro-review] — ✅ pro-review (`$(QFL_BUNDLE_ID)`, `git grep DEVELOPMENT_TEAM` пусто)
- `AC-4.4` WHEN строки кнопки и ошибок THEN только в ARB, три локали — [verify: i18n-sweep] — ✅ i18n-sweep (499 ключей ×3, разность пуста)
- `AC-4.5` WHEN `flutter analyze` / `flutter test` THEN 0 issues, тесты ≥ baseline 705 — [verify: pro-review] — ✅ analyze 0, test 727 (+1 skip)
- `AC-4.6` WHEN пуш на бета-сборку iOS THEN доходит (APNs под Team ID друга); `codesign -d --entitlements` сборки из TestFlight-экспорта даёт `aps-environment=production`, Debug — `development` — [live: user-side] — статика ✅ pro-review, `codesign` TestFlight-ipa ✅ `production`, пуш на Debug-сборку iPhone ✅; пуш на установленной TestFlight-сборке → AC-6.1 (решение пользователя 2026-10-09)
- `AC-4.7` WHEN вход через Apple отменён человеком THEN ошибки нет, экран входа на месте; WHEN SDK или `auth/apple/` вернули отказ THEN текст ошибки из ARB, вход по номеру доступен — [verify: widget-тест + pro-review] — ✅
- `AC-4.8` WHEN `GET /config/` THEN есть `apple_sign_in_enabled == bool(QFL_APPLE_CLIENT_IDS)`, схема и Dart-клиент перегенерированы в этапе, `make lint/type/test` чисто — [verify: pro-review] — ✅ ruff/format/mypy 0, тесты /config/ 159 ✅ (1 падение `test_dev_access` — env контейнера стенда, падает и на чистом HEAD)
Пайплайн: ~~kickoff~~ · ~~implement~~ · ~~pro-review~~ · ~~i18n-sweep~~ · ~~deps-audit~~ · ~~dead-code~~ · ~~user-review~~ (свой iPhone, локальный бэкенд через туннель, `TEST-PLAN.md`) · commit
- [x] kickoff: 2026-10-09
- [x] commit: `e290970` `QFL-closed-test: вход через Apple и Telegram на iOS, бета-сборка` + догоняющий — выбор плиста Firebase по bundle ID, `TEST-PLAN.md`

<!-- перенесено 2026-10-09 -->
### Этап 5: домен и живая проверка Cloudflare (AC-1…AC-4 этапа 2 W13)  ops  `logic-only`  [status: done]
Что есть: заявка `qflkz.eu.org` в очереди с 2026-10-06, зона в Cloudflare; nginx под Origin CA; рецепт
проверки — `deploy/README.md` «Cloudflare (этап 2)».
Что сделать: делегирование, сертификат Origin CA, nginx на новом конфиге, firewall; AC W13: реальный IP,
кеш `/static/`, 429, TLS без петли.
Решения: 2026-10-07 — HTTPS для устройств ждёт eu.org (без sslip.io и без cleartext-исключений).
2026-10-09 (kickoff) — домен `qflkz.xyz` (корень, без поддомена; eu.org — запасной); на VPS на этом этапе `main`,
ветка задачи с `providers/0001` — на этапе 6 одним переходом; IP эфемерный, не резервируем — шаг сверки A-записи в
README; `web` после этапа остаётся поднятым; этап 5 идёт раньше этапа 4.
Критерии приёмки:
- `AC-5.1` WHEN `curl https://qflkz.xyz/api/v1/` THEN 200 через Cloudflare, http → https без петли — [verify: user-review] ✅ user-review
- `AC-5.2` WHEN AC-1…AC-4 этапа 2 W13 по рецепту README на `qflkz.xyz` THEN все проходят — [verify: user-review] ✅ user-review
- `AC-5.3` WHEN после firewall (шаг 7 README) `curl -k https://35.223.106.155/` с машины пользователя THEN таймаут — 443 открыт только Cloudflare — [verify: user-review] ✅ user-review
Пайплайн: kickoff · implement (ops) · user-review · commit (журнал + README)

<!-- перенесено 2026-10-10 -->
### Этап 6: стенд на VPS и сухой прогон тура  ops  [status: done]
Решения (kickoff 2026-10-09): AC-6.4 — секретный заголовок клиента (dart-define) + WAF Cloudflare на `/api`/`/media`, `/admin` — тем же ключом в WAF, браузер шлёт его расширением (Cloudflare Access отпал 2026-10-09: Zero Trust требует карту, пользователь отказался); `name_kk` 11 стадионов — в этапе 6 (фикстура/сид); якорь `verify_fantasy_round` строит свою серию как прежде (независимость от движка), а серию стенда с тем же стартом уводит в сезон +10000 внутри откатываемой транзакции (+тест; на implement вместо «считать по серии стенда»); gunicorn `--workers 2 --timeout 60`, своп — по итогу прогона; гард стенда — на старте web/worker/beat, провайдер стенда — в `.env.prod`.
Что есть: стек W13 на e2-micro 1 ГБ, `web` поднят (этап 5), `main` на VPS, `manage.py` — `--skip-checks`; медиа стенда вне
git и вне бакета SeaweedFS; бэкапы и мониторинг заведены.
Что сделать: `.env.prod` под `replay`, Apple/Telegram (`QFL_APPLE_CLIENT_IDS=kz.qfl.qfl.beta`, платформы);
медиа в бакет (раскладка скриптом, `seed-mock-media` не звать); `verify_fantasy_round --round 1` на стенде падает
`fantasyseries_unique_start` (его серия сверки = серия повтора 1–2) — обойти/поправить до AC-6.2; раскладка стенда этапа 2 + `seed-kit-images`
(`setup_replay_stand` формы не раскладывает — на чистой базе поле в цветных блоках, найдено на прогоне AC-2.5); бэкап перед
стартом; сухой прогон тура 1 ×N без тестеров — память, своп, задержка очереди; сборки этапа 4 с адресом домена.
Критерии приёмки:
- `AC-6.1` WHEN устройство открывает бета-сборку из TestFlight THEN API отвечает по домену, вход Apple/Telegram проходит, пуш доходит (боевой APNs — хвост AC-4.6) — [live: user-side] — ⏸ перенесён на последний шаг перед тестерами (нужен аккаунт команды друга); на Profile-сборке ✅ 2026-10-09
- `AC-6.2` WHEN сухой прогон тура 1 ×2 (×6, второй — после `--restart`) THEN `RestartCount` контейнеров = 0, в `dmesg` нет OOM, в логе `web` 0 `WORKER TIMEOUT`, алерта задержки очереди нет, якорь — 0 расхождений — [verify: user-review] — прогон 1 ✗ (очередь, CPU 100%); прогон 2 (после `4db6d8f`) ✅ 2026-10-10: алертов 0, restarts 0, OOM 0, WORKER TIMEOUT 0, задачи ~50–60 с/10 мин, якорь 0; оговорка — своп (п. «память» ниже)
- `AC-6.3` WHEN бэкап перед стартом THEN `deploy-backup-verify` OK — [verify: user-review]
- `AC-6.4` WHEN запрос к `/api/` или `/media/` без заголовка клиента THEN 403 от Cloudflare; бета-сборки с заголовком работают; `/admin/` без заголовка — 403 — [verify: user-review] — ✅ 2026-10-09: без ключа `/api/`, `/media/`, `/admin/` → 403, с ключом 200 (curl), `/admin/` в браузере с расширением → вход Django
- `AC-6.5` WHEN `docker compose restart` web/worker/beat THEN провайдер остаётся `replay`; `QFL_REPLAY_STAND=1` без `replay` (и база стенда с `mock`) — старт падает с причиной — [verify: тест + user-review] — ✅ тест + локально; ✅ VPS 2026-10-09 22:37: `restart worker` → `ready`, `provider=replay stand=1`; пробный celery с `mock` → rc=1 + причина
- `AC-6.6` WHEN казахский интерфейс на стенде THEN у всех стадионов `name_kk` заполнен (не русское имя) — [verify: тест + user-review] — ✅ тест; ✅ на стенде 2026-10-09 (11/11)
Пайплайн: kickoff · implement (ops + `deploy/README.md`) · pro-review (по дифу конфигов) · user-review · commit
- [x] kickoff  - [x] implement (код)  - [x] pro-review (`checks/pro-review-6.md`, `-6-2.md`, `-6-3.md`)  - [x] commit (код)  - [x] VPS + user-review AC-6.2…6.6  - [⏸] AC-6.1 → этап 7

<!-- перенесено 2026-10-10 -->
### Этап 6a: своя команда замороженного тура на поле с очками, ожидание сети для матча  [status: done]
Решения (пользователь, 2026-10-09, во время сухого прогона): вопрос «тур заморожен» — вариант C (как в FPL: поле с live-очками на карточках), вопрос кеша — вариант B (сделать до тестеров).
Что есть: `/fantasy/my-team/` отдаёт только `upcoming`-тур (`teams.py:243-265`, `series.py:47-70`) → «Ашық тур жоқ» (`fantasy_screen.dart:223`); `rounds/<n>/points/` уже отдаёт состав и `entries` любого тура (`RoundPointsSerializer`), «Тур қорытындысы» — список (`points_screen.dart:163`), live-опрос `liveRoundPointsProvider`; `SquadField` умеет read-only (`editing: null`), очков на карточке нет. Кеш: `CacheFirstLoad` (`cache_first_load.dart:20-32`) — кеш сразу, сеть фоном; ожидания сети с таймаутом нет.
Решения (kickoff 2026-10-10): поле с очками — на «Тур қорытындысы» (переключатель поле/список, по умолчанию поле), «Менің командам» без открытого тура показывает то же поле последнего замороженного тура — покрывает и live тура 1 при уже заведённом туре 2 (`current_round` отдаёт только `upcoming`, `series.py:47`); состав — как заморожен на дедлайне, у вышедшего с лавки — метка замены, очки не пошедших в зачёт приглушены; множитель капитана — из `reckoning.captain_multiplier`, не ×2; автоповтор матча — 3 попытки × 5 с; в этап взяты цвета зон таблицы (п. 6 TODO 2026-10-09) и root-cause `499` из пуша (п. 10). Бэкенд/контракт фэнтези не меняются (всё есть в `RoundPointsSerializer`). design_source: none → дизайн проверяется на user-review.
Критерии приёмки:
- `AC-6a.1` WHEN открыт «Тур қорытындысы» THEN по умолчанию — поле состава тура только для чтения (переключатель поле/список, список — как сейчас); на карточке — очки игрока за тур с множителем капитана из `reckoning.captain_multiplier`, у вышедшего с лавки — метка замены, у не пошедших в зачёт — приглушены; сумма очков в зачёте = `points` итога; сверху — `RoundTotalCard`; в `live` очки обновляются `liveRoundPointsProvider` (30 с); тур не пересчитан (`points == null`) → «—» на карточках и в итоге, не 0; загрузка — индикатор, ошибка — `StatusView` с повтором — [verify: тест + user-review] — ✅ тест (pro-review PASS) · ✅ user-review 2026-10-10 (iPhone, Profile)
- `AC-6a.2` WHEN открытого тура нет, а замороженный (`locked`/`provisional`/`final`) есть THEN «Менің командам» и «Құрамды таңдау» показывают поле последнего по дедлайну замороженного тура как в AC-6a.1 вместо «Ашық тур жоқ»; замороженных нет → «Ашық тур жоқ» как сейчас — [verify: тест + user-review] — ✅ тест (pro-review PASS) · ✅ user-review 2026-10-10 (iPhone, Profile)
- `AC-6a.3` WHEN открытый тур есть THEN «Менің командам» — как сейчас (редактирование) — [verify: тест] — ✅ тест (pro-review PASS)
- `AC-6a.4` WHEN открывается незавершённый матч и кеш есть THEN экран ждёт сеть до 700 мс: успела — свежие данные без плашки, не успела — кеш с плашкой возраста (§3.4), сеть догоняет; обновление не удалось → автоповтор до 3 раз с шагом 5 с, затем плашка остаётся; завершённый матч — из кеша сразу; таблица/каталог/туры — поведение не меняется — [verify: тест + user-review] — ✅ тест (pro-review PASS) · ⏸ user-review — переход из пуша вживую на прогоне этапа 7 (тур не шёл)
- `AC-6a.5` WHEN `499` в логе nginx THEN по строке видно, сколько ждал клиент и сервер: формат `qfl` с `rt=$request_time urt=$upstream_response_time`, одна строка на запрос (`access_log` в `server`, не рядом с образовским на уровне http); root-cause п. 10 записан в журнал — [verify: `nginx -t` + запрос в контейнере nginx образа стенда] — ✅ 2026-10-10 (переформулирован после root-cause: исходное «клиент отменяет запрос» опровергнуто)
- `AC-6a.6` WHEN таблица с зонами THEN «Чемпион» и «Лига чемпионов» различимы: разница цветов ΔE2000 ≥ 20 между любыми двумя (тест считает по `DEFAULT_ZONES`), вид — на user-review (тема у приложения одна, тёмная: `app.dart:52`); правка `setup_standing_zones.DEFAULT_ZONES` + данные стенда — [verify: тест + user-review] — ✅ тест (pro-review PASS) · ✅ user-review 2026-10-10, зоны на VPS применены
Вне этапа: офлайн для фэнтези (кеша у команды нет by design, W6); пустая «Менің командам» без единого тура серии — как сейчас.
Пайплайн: kickoff ✅ · implement ✅ · stage-check ✅ · user-review ✅ · commit ✅ (`a7f960a`…`caa0bbb`)
