# task-converge — QFL-closed-test, прогон 1 (2026-10-13, HEAD 0f1ed20)

Метрики: критериев 70 (этапы 1–7 с 3a/6a/6b/6c), решений ~25, платформ 3 (backend, mobile, ops/deploy; landing не затронут).
Находки: missing 0 / partial 0 / contradicts 0 / unrequested 0.

| # | Тип | Severity | Намерение | Что в коде | Как проверено |
|---|-----|----------|-----------|------------|---------------|
| — | — | — | расхождений нет | — | см. ниже |

## Что проверено на HEAD (без diff)
- Этап 1: `providers/replay.py` (ImproperlyConfigured на пустой/кривой конфиг, LINEUP_LEAD 60, перерыв 15, live_phase), `ReplaySettings`, регистрация в factory; `test_providers_replay.py` (24).
- Этап 2: `replay_stand.py` (FAST_INTERVALS: live 10 с, календарь/таблица/пересчёт 1 мин, статистика 5 мин; заморозка 1 мин и напоминания 1 ч уже штатные в SCHEDULE фантези, return к штатному из SCHEDULE), гард стенда, `test_replay_stand.py`.
- Этап 3: `matches/var.py`, админка MatchEvent (причина обязательна, restore, предупреждение для final), `test_matches_var.py` (в т.ч. AC-3.5 команда без выходов).
- Этап 3a: каналы `qfl_match`/`qfl_fantasy` (push_categories.py, MainActivity.kt, манифест, push_host.dart с именами из ARB), `navigateFromPush`, тесты channel_id по категориям.
- Этап 4: `AppleAuth`, `/config/` apple_sign_in_enabled (api_views, openapi.yaml, Dart-клиент), xcconfig (`QFL_BUNDLE_ID`, `QFL_APS_ENVIRONMENT`: Debug development, Release production, Profile development), Beta.local.xcconfig в .gitignore, entitlement applesignin.
- Этап 5/6 (ops): nginx `log_format qfl` с rt/urt, `QFL_CLIENT_KEY` -> `X-QFL-Client`, `stand_config_conflict`, ASIDE_SEASON_SHIFT в verify_fantasy_round, `setup_stadium_names`, TEST-PLAN (очистка данных после --restart). Решение kickoff «workers 2» заменено 1×4 потока — задокументировано в журнале 2026-10-10 (не противоречие).
- Этап 6a: `_NoOpenRound` показывает поле последнего сыгранного тура, `RoundPointsBody`, captainMultiplier из reckoning, `matchNetworkPatience` 700 мс/3×5 с, зоны таблицы (ΔE-тест).
- Этап 6b: MenuAnchor отсутствует в lib, `choice_sheet.dart`, `explanation_sheet.dart` в FDR и битве, тест контраста зоны вылета.
- Этап 6c: `StartupGate.patience = 2 с`, launch_screen, Android adaptive/monochrome/splash v31, iOS AppIcon dark/tinted, LaunchImage.
- Этап 7: исходы AC-7.1…7.5 подтверждены журналом/чеклистом, кода нет по определению.
- Конвенции: ARB kk/ru/en = 510/510/510; хардкод цветов и пользовательских строк вне ARB/theme в lib/features, lib/core — не найден; секреты (service-account, Beta.local.xcconfig) в .gitignore, в git не отслеживаются.

## Под вопросом
- F1 (перенос старта тура на сегодня не двигает дедлайн из-за троттлинга `sync_matches`; фикс отложен решением пользователя 2026-10-12, записан в TODO) — известный дефект только стенда; не находка, но в PR-описание его стоит вынести как известное ограничение.

## Проверяет человек
- AC-4.6 [live: user-side] (боевой APNs / TestFlight-пуш — W14).
- AC-6.1 [live: user-side] (TestFlight, вход Apple/Telegram, пуш — перенесён, «Не включено в план»).
- Android вживую (вход Telegram, звук канала) и 3–4 тестера — AC-7.3/7.4 приняты суженно (iOS, 2 команды), в «Не включено в план».
