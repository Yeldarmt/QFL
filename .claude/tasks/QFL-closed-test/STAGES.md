# QFL-closed-test: закрытый тест на устройствах с ускоренным проигрывателем тура
Figma: нет (design_source: none)  Ветка: `feature/QFL-closed-test`  Контексты: backend | mobile | ops (VPS)
Обновлено: 2026-10-07

## Статус: этап 2 — чекеры пройдены, ждёт user-review AC-2.5 и коммит; этапы 1–4 от домена не зависят, 5–7 ждут eu.org

Вход: `FEATURE-MAP.md` (база `3d7e9ea`), память `closed-device-test-plan` (решения 2026-10-06/07).
Сценарий теста: 3–4 тестера (Android + iOS) входят, собирают составы → тур 1 до конца → трансферы →
тур 2. Матчи — повтор туров 1–2 сезона-2026 из фикстуры с множителем скорости (протоколы есть
только у них). Этап 5 W13 «Живой тур на боевых данных» тест не закрывает.

## Этапы

### Этап 1: проигрыватель тура — провайдер `replay`  `logic-only`  [status: done]
Решения: ingest, движок очков и клиент не меняются — проигрыватель живёт целиком за `DataProvider`.
- [x] commit: `QFL-closed-test: проигрыватель тура — повтор протоколов с множителем скорости`
Полная запись: STAGES-ARCHIVE.md — «Этап 1: проигрыватель тура — провайдер `replay`  `logic-only`  [status: done]»

### Этап 2: стенд под повтор и ускоренное расписание  `logic-only`  [status: todo]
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
- `AC-2.5` WHEN локальный прогон тура 1 ×6 от раскладки до `provisional` THEN заморозка, live, пуши о голах, `provisional` и очки совпадают с якорем `verify_fantasy_round.py --round 1` — [verify: user-review] ⏳ user-review
Пайплайн:
- [x] kickoff
- [x] implement
- [x] figma-compare      [skip: logic-only]
- [x] devtools-verify    [skip: logic-only]
- [x] pro-review         (checks/pro-review-2.md)
- [x] dead-code          (checks/dead-code-2.md)
- [x] i18n-sweep         [skip: нет признака]
- [x] deps-audit         [skip: нет признака]
- [ ] user-review        (AC-2.5 — локальный прогон тура 1 ×6)
- [ ] commit: `QFL-closed-test: стенд повтора туров 1–2 и ускоренное расписание`

### Этап 3: отмена события по VAR в админке  `logic-only`  [status: todo]
Что есть: `MatchEvent.is_voided/voided_reason`, очки/счёт/пуши его уважают; выставить флаг нечем — ни
ingest, ни админки `MatchEvent` нет; `apply_match_details` событий не удаляет и `is_voided` не трогает.
Что сделать: админка `MatchEvent` (только чтение источниковых полей) с действиями «отменить по VAR» (с
причиной) и «снять отмену»; логика — функцией в `apps/matches/` (не во вьюхе), после — пересчёт затронутых
туров; счёт матча после отмены — решение kickoff (табло источника vs счёт из событий).
Переиспользовать: `recalculate_round`, `round_points_corrected`, `is_voided` в сериализаторе и клиенте.
Решения: 2026-10-07 — пользователь выбрал admin-action (не сценарий в проигрывателе и не снятие пункта).
Критерии приёмки:
- `AC-3.1` WHEN администратор отменяет гол с причиной THEN `is_voided=True`, `voided_reason` записан, очки после пересчёта откатываются, пуш об изменении очков уходит — [verify: pro-review]
- `AC-3.2` WHEN отмену снимают THEN очки возвращаются — [verify: pro-review]
- `AC-3.3` WHEN повторный проход ingest/проигрывателя по тому же событию THEN отмена не слетает — [verify: pro-review]
- `AC-3.4` WHEN отменённый гол открыт в приложении THEN он показан отменённым — [verify: user-review]
Пайплайн: kickoff · implement · pro-review · user-review · commit (дизайн-чекеры skip)
- [ ] commit: `QFL-closed-test: отмена события матча по VAR из админки`

### Этап 4: вход на iOS через Apple и Telegram, бета-сборка  [status: todo]
Что есть: на iOS только вход по телефону; кнопки Apple, пакета и entitlement нет (`sign_in_screen.dart:27`);
бэкенд `auth/apple/` и `apple_sign_in_enabled` готовы; кнопка Telegram гейтится `QFL_TELEGRAM_PLATFORMS`
(`config_provider.dart:120`), схема `qfl://` в iOS `Info.plist:51` есть; `kz.qfl.qfl`, `DEVELOPMENT_TEAM` не задан.
Что сделать: кнопка Sign in with Apple по `apple_sign_in_enabled` (пакет — проверить дату релиза, §11),
entitlement `com.apple.developer.applesignin`; бета-конфигурация iOS `kz.qfl.qfl.beta` с Team ID друга, не
ломая `kz.qfl.qfl`; Telegram на iOS — регистрация платформы в BotFather (bundle ID + Team ID),
`QFL_TELEGRAM_PLATFORMS=android,ios`, проверка возврата на устройстве; рецепт сборки (dart-define: API,
Sentry, окружение) для Android и iOS; Firebase-приложение и APNs-ключ под beta-ID (конфиги вне git).
Решения: 2026-10-07 — на iOS оба входа, Apple и Telegram, на Team ID друга; тестовые SMS-коды не основной путь.
Критерии приёмки:
- `AC-4.1` WHEN `apple_sign_in_enabled=false` THEN кнопки Apple нет; WHEN `true` на iOS THEN кнопка есть, вход создаёт сессию — [verify: user-review]
- `AC-4.2` WHEN `QFL_TELEGRAM_PLATFORMS` содержит `ios` THEN на iPhone есть кнопка Telegram, вход и возврат в приложение работают — [verify: user-review]
- `AC-4.3` WHEN бета-сборка iOS THEN bundle ID `kz.qfl.qfl.beta`, основная конфигурация по-прежнему `kz.qfl.qfl`, Team ID в репозиторий не попал — [verify: pro-review]
- `AC-4.4` WHEN строки кнопки и ошибок THEN только в ARB, три локали — [verify: i18n-sweep]
- `AC-4.5` WHEN `flutter analyze` / `flutter test` THEN 0 issues, тесты ≥ baseline 705 — [verify: pro-review]
- `AC-4.6` WHEN пуш на бета-сборку iOS THEN доходит (APNs под Team ID друга) — [live: user-side]
Пайплайн: kickoff · implement · pro-review · i18n-sweep · deps-audit · user-review (симулятор/устройство, локальный бэкенд) · commit
- [ ] commit: `QFL-closed-test: вход через Apple и Telegram на iOS, бета-сборка`

### Этап 5: домен и живая проверка Cloudflare (AC-1…AC-4 этапа 2 W13)  ops  [status: blocked — домен eu.org]
Что есть: заявка `qflkz.eu.org` в очереди с 2026-10-06, зона в Cloudflare; nginx под Origin CA; рецепт
проверки — `deploy/README.md` «Cloudflare (этап 2)».
Что сделать: делегирование, сертификат Origin CA, nginx на новом конфиге, firewall; AC W13: реальный IP,
кеш `/static/`, 429, TLS без петли.
Решения: 2026-10-07 — HTTPS для устройств ждёт eu.org (без sslip.io и без cleartext-исключений).
Критерии приёмки:
- `AC-5.1` WHEN `curl https://<домен>/api/v1/` THEN 200 через Cloudflare, http → https без петли — [verify: user-review]
- `AC-5.2` WHEN AC-1…AC-4 этапа 2 W13 по рецепту README THEN все проходят — [verify: user-review]
Пайплайн: kickoff · implement (ops) · user-review · commit (журнал + README)

### Этап 6: стенд на VPS и сухой прогон тура  ops  [status: todo — после этапа 5]
Что есть: стек W13 на e2-micro 1 ГБ, `web` остановлен, `manage.py` — `--skip-checks`; медиа стенда вне
git и вне бакета SeaweedFS; бэкапы и мониторинг заведены.
Что сделать: `.env.prod` под `replay`, Apple/Telegram (`QFL_APPLE_CLIENT_IDS=kz.qfl.qfl.beta`, платформы);
медиа в бакет (раскладка скриптом, `seed-mock-media` не звать); раскладка стенда этапа 2; бэкап перед
стартом; сухой прогон тура 1 ×N без тестеров — память, своп, задержка очереди; сборки этапа 4 с адресом домена.
Критерии приёмки:
- `AC-6.1` WHEN устройство открывает бета-сборку THEN API отвечает по домену, вход Apple/Telegram проходит — [live: user-side]
- `AC-6.2` WHEN сухой прогон тура 1 THEN нет OOM/рестартов контейнеров, алерта задержки очереди нет, очки = якорю — [verify: user-review]
- `AC-6.3` WHEN бэкап перед стартом THEN `deploy-backup-verify` OK — [verify: user-review]
- `AC-6.4` WHEN стенд с медиа THEN он не публичен (доступ только тестерам) — [verify: user-review]
Пайплайн: kickoff · implement (ops + `deploy/README.md`) · pro-review (по дифу конфигов) · user-review · commit

### Этап 7: закрытый тест — тур 1, трансферы, тур 2  [status: todo]
Что сделать: прогон с тестерами по сценарию; VAR-отмена из админки (этап 3) на одном голе; сверка очков
(мониторинг + ручной якорь), фиксация `final`, ручная корректировка; журнал находок
`checks/closed-test-findings.md`. Код — только фиксы найденного.
Критерии приёмки:
- `AC-7.1` WHEN тур 1 закрыт THEN 0 расхождений очков с ручным расчётом у всех команд (с учётом VAR-отмены) — [verify: user-review]
- `AC-7.2` WHEN трансферы между турами THEN штраф, бюджет и лимит клуба соблюдены — [verify: user-review]
- `AC-7.3` WHEN тур 2 закрыт и `final` THEN 0 расхождений, пуши дошли на обеих платформах — [verify: user-review]
Пайплайн: kickoff · прогон · user-review · commit (журнал + фиксы)

## Финальные проверки (после всех этапов)
- [ ] full-checks: backend `lint`, `type_check` (baseline 0), `test` (baseline 1137); mobile `flutter analyze`, `flutter test` (baseline 705) — на HEAD через `run-check.mjs`
- [ ] floor-guard: `node …/scripts/floor-guard.mjs --base origin/main`
- [ ] pro-review whole-branch (opus)
- [ ] security-review (гард стенда, тестовые коды входа вне DEBUG, ATS/cleartext)
- [ ] metrics-guard      (skip — `bundle_size` в конфиге нет; размер APK меряется руками при этапе 4)
- [ ] ds-parity          (skip — UI-кита нет)
- [ ] dead-code
- [ ] i18n-sweep
- [ ] deps-audit
- [ ] coverage: каждый `AC-*` закрыт верификатором или `[live: user-side]`
- [ ] task-converge
- [ ] test-plan: `TEST-PLAN.md` — рецепт стенда повтора, сборок, прогона
- [ ] confirmations: блок «Ожидают подтверждения» пуст
- [ ] wrapup: `PR.md`; пуш и PR — вручную пользователем

## Покрытие дизайн-источника
Дизайн-источника нет. Покрытие — по пунктам сценария закрытого теста (память `closed-device-test-plan`):
| Пункт сценария | Этап |
|---|---|
| Матчи тура — ускоренный повтор | 1, 2 |
| Дедлайн и заморозка, капитан и автозамена | 2 (AC-2.5), 7 |
| Пуши, гол | 2 (AC-2.5), 4 (AC-4.6), 7 |
| Отменённый VAR | 3, 7 |
| Фиксация `final` и ручная корректировка | 7 (admin готов) |
| Трансферы со штрафом/бюджетом/лимитом, фишка | 7 |
| Мини-лига по коду, механики W12 | 7 |
| Сверка очков (мониторинг + ручная) | 2 (AC-2.5), 6, 7 |
| Вход: Apple и Telegram на iOS, Telegram на Android | 4, 6 |
| Sentry в сборке | 4 |
| Бэкап стенда перед стартом | 6 |
| Медиа на стенде, не публично | 6 |
| HTTPS-домен и Cloudflare после eu.org | 5 |

## Общие элементы (пересечения этапов)
| Элемент | Этапы | Владелец (строит) | Где лежит |
|---|---|---|---|
| Конфигурация проигрывателя (старт тура, множитель) | 1, 2, 6, 7 | 1 | `backend/apps/providers/replay.py` + settings |
| Гард «только стенд повтора» | 2, 6 | 2 | рядом с `seed_mock` / `config/settings/guards.py` |
| Ускоренное расписание beat | 2, 6, 7 | 2 | management-команда в `apps/providers/` |
| Рецепт сборки (dart-define) | 4, 6, 7 | 4 | `TEST-PLAN.md` / `deploy/README.md` |
| Пересчёт туров после ручной правки (VAR) | 3, 7 | 3 | `apps/matches/` + `fantasy.recalculation` |
| Адрес API по HTTPS (домен) | 4 (dart-define), 6 | 5 | `deploy/` |
| Сверка очков (якорь + мониторинг) | 2, 6, 7 | готово (W13-anchor) | `backend/scripts/verify_fantasy_round.py` |

## ⚠ Ожидают подтверждения пользователя
—

## Не включено в план
- Этап 5 W13 «Живой тур на боевых данных» — требует реальный ingest с kffleague.kz (403), уходит в W14.
- Боевой SMS-провайдер — отдельный тикет (§12).

## Журнал
2026-10-07 — карта фичи `FEATURE-MAP.md` (база `3d7e9ea`); черновик плана из 7 этапов, три развилки вынесены на согласование.
2026-10-07 — развилки решены пользователем: VAR — admin-action (этап 3); iOS — Apple и Telegram на Team ID друга (этап 4); HTTPS — ждать eu.org, Cloudflare встал этапом 5 перед стендом на VPS (6) и тестом (7).
2026-10-07 — разбивка из 7 этапов согласована пользователем без правок; следующий — kickoff этапа 1.
2026-10-07 — kickoff этапа 1: конфиг проигрывателя — строка в БД (смена множителя без рестарта и скачка минуты; старт тура 2 назначается из админки после трансферов — это же закрывает развилку «Решения» этапа 2); расписание — слоты с шагом (порядок оригинала без ночного простоя). Критерии уточнены до измеримых (границы таймов, перерыв 15′, окно составов 60′), добавлен AC-1.7 про раскладку слотов. Сверка фикстуры: счёт из событий = счёт фикстуры у всех 16 матчей.
2026-10-07 — этап 1 реализован: `ReplaySettings` (миграция `providers/0001`, админка, история множителя), `ReplayProvider` поверх `MockProvider` (тот же `source_key=mock`), регистрация в `PROVIDERS`; 38 тестов в `tests/test_providers_replay.py` на AC-1.1…1.7, включая прогон тура 1 по тикам через `apply_match_details` = `seed_mock`. Туры 23+ сдвигаются обязательно: тур 24 фикстуры стоит на 2026-10-23, без сдвига `sync_matches` запросил бы несуществующий протокол.
2026-10-07 — stage-check этапа 1: pro-review — Approve with comments, critical/major 0, minor 3 (все подтверждены и починены), nit 2 оставлены. Починено: `live_phase` непуст во всех фазах, у перерыва и финала есть минута и тайм — иначе `_apply_updates` (`mappers.py:127`) оставлял в базе `halftime` до конца матча; расстановка/тренеры/цвета не раньше окна составов; туры 23+ не ближе суток к последнему слоту тура 2. Тест AC-1.5 сверяет на каждом тике фазу, минуту и тайм в базе с выдачей проигрывателя. Отчёт — `checks/pro-review-1.md`.
metrics: stage=1 checkers=pro-review skipped=figma-compare,devtools-verify,dead-code,i18n-sweep,deps-audit findings=5 dropped=0 iterations=1 fresh=no escalations=0 floor=0 diff=+1281/-0
2026-10-08 — kickoff этапа 2: `AC-2.1` противоречил решению этапа 1 (тур 2 без старта → `round_deadline` его пропускает, `lock_due_rounds` не создаёт) — переформулирован, добавлен `AC-2.6`: тур серии 2 создаётся сохранением старта в админке (чтобы назначать тур 2 без shell на VPS). Соперники — без сыгранных туров (рейтинг и лиги не пустые на 3–4 тестерах). Интервалы ускорения фиксированы, `AC-2.5` — ×6 вместо неизмеримого ×N.
2026-10-08 — implement этапа 2, вскрылось до кода и решено пользователем: цены — по турам 1–2 до сброса (иначе все по полу линии), таблица при повторе — из повторённых матчей (`AC-2.7`; мок отдавал итог тура 2 с первой минуты теста).
2026-10-08 — этап 2 реализован: `setup_replay_stand` (seed_mock → серия 1–2, правила, цены → сброс туров 1–2 с журналом пушей по матчам → сезон через проигрыватель → тур серии 1, лиги, соперники `--squad-round 1`, уровни; `--restart` после сухого прогона), `setup_replay_schedule --fast/--normal`, хук админки `schedule_round_2`, таблица повтора (`standings_from_matches` общая с фикстурой), флаг `QFL_REPLAY_STAND`, цели `make replay-*`. Фазы на стенде не заводятся: тур 2 появляется позже, а начавшуюся фазу `setup_fantasy_phases` не расширяет. 20 тестов (`test_replay_stand.py`, AC-2.7 в `test_providers_replay.py`, `--squad-round` в `test_fantasy_rivals_seed.py`); полный прогон 1199 passed, ruff и mypy чисты.
2026-10-08 — stage-check этапа 2: pro-review — Request changes (major 1, minor 1, nit 2; 4 отброшены самим ревьюером), dead-code — чисто. Починено: `--restart` стирает старт тура 2 прошлого прогона (иначе тур серии 2 открывался при раскладке), сдвиг тура 1 за назначенный тур 2 — понятный отказ вместо `ImproperlyConfigured`; `make replay-stand` без `START` — ясная ошибка; сброс чистит `referee`/`protocol_url`. Оставлено (nit): `seed_fantasy_rivals` импортирует `replay_stand` — новая связь fantasy → providers. +2 регрессионных теста. Отчёты — `checks/pro-review-2.md`, `checks/dead-code-2.md`.
metrics: stage=2 checkers=pro-review,dead-code skipped=figma-compare,devtools-verify,i18n-sweep,deps-audit findings=4 dropped=0 iterations=1 fresh=no escalations=0 floor=0 diff=+1117/-105
