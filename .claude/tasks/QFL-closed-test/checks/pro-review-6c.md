# pro-review 6c (stage mode, база HEAD f7aafee, рабочее дерево)

Вердикт: Approve with comments. flutter test 777 зелёных, flutter analyze чисто.

## Findings
- 🟡 minor: AC-6c.3 вторая половина («конфиг ответил раньше и версия устарела -> сразу экран обновления») тестом не покрыта: startup_gate_test не поднимает UpdateGate, update_gate_test идёт через harness без проверки порядка. Добавить тест гейтов вместе (config minAppVersion 9.0.0 + кеш -> UpdateRequiredScreen, LaunchScreen/приложение не мелькают).
- 🟡 minor: устаревшие комментарии «старт не гейтится»: lib/core/config/config_provider.dart:67, lib/core/time/time_providers.dart:21, lib/features/standings/standings_providers.dart:49, test/core/update/update_gate_test.dart:49 (+ test/features/language_test.dart:29, standing_zones_test.dart:40). Стало «ждёт до 2 с».
- 🟡 minor: LaunchScreen хардкодит числа в виджете (fontWeight 800, letterSpacing 1.2/2.4, радиус мяча 7, пропорции) — пропорции оправданы холстом знака, типографику лучше вынести в app_typography/тему (CLAUDE.md: типографика через core/theme).
- ⚪ nit: _CentreMarkings и _PitchMarkings (squad_field.dart:503) — разные разметки (центр поля vs штрафная+круг), общий только цвет/толщина 1.5; дублем не считаю. Константа _lineWidth=1.5 повторена — можно общую в AppSizes.
- ⚪ nit: .claude/tasks/QFL-closed-test/STAGES.md.bak — untracked мусор, не коммитить.

## Проверено без замечаний
- StartupGate: `_lifted = true` в build без setState корректен: идемпотентное присваивание, таймер отменяется, следующая сборка возвращает child без watch; таймер отменяется в dispose; select по hasValue||hasError, перезагрузка конфига гейт не возвращает (тест). Гейт между UpdateGate и PushHost: при устаревшей версии UpdateGate подменяет дерево, StartupGate не строится; конфиг из кеша известен в том же кадре, мигания нет.
- Android: адаптивная иконка (background/foreground/monochrome, safe zone 66dp соблюдена), mipmap-anydpi-v26, values-v31 (windowSplashScreenAnimatedIcon 288dp/круг 192dp, концы линии внутри круга), colors.xml; удаление values-night/drawable-v21 безопасно — values/styles.xml и launch_background покрывают оба режима (приложение тёмное). Манифест ссылается на @mipmap/ic_launcher, @style/LaunchTheme/NormalTheme — всё есть.
- iOS: single-size AppIcon.png 1024 без альфы (hasAlpha: no), dark/tinted 1024 с альфой допустимо; Contents.json корректен для iOS 18; LaunchImage 96/192/288 соответствует storyboard (96x96), фон #0E1116.
- ARB: launchTagline в kk/ru/en, исключение в arb_completeness_test обосновано.

## AC
- AC-6c.2 — PASS — замер: тест 'конфига нет и за две секунды' (pump patience-1ms: LaunchScreen; +1ms: приложение), 'пока конфига нет' проверяет QFL + ФЭНТЕЗИ-ФУТБОЛ; потолок StartupGate.patience = 2 с (lib/core/startup/startup_gate.dart:31), ожидание configProvider value/error (startup_gate.dart:68); test/core/startup/startup_gate_test.dart:63-98. Визуальная часть — user-review.
- AC-6c.3 — PASS частично — офлайн без кеша: <=2 с -> приложение (startup_gate_test.dart:85-98), ошибка снимает сразу (:100), снятый гейт не возвращается (:111). Часть «версия устарела -> сразу экран обновления» логикой верна (app.dart:47-52), но тестом не подтверждена (finding 1).
