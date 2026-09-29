# QFL-W12b — архив закрытых этапов

Полные записи закрытых этапов из `STAGES.md`. Активный файл держит только свёрнутый блок
(заголовок + статус + коммит + 1–2 строки решений) — подробности здесь.

## Этап 1: Сетка сложности соперника (Fixture Difficulty Rating)  [status: done]
Скриншоты: `08.17.16`–`08.17.45` (сетка + легенда + пагинация + справочные блоки)
Что есть (из FEATURE-MAP): `FantasySeries.rounds` уже несёт fixtures всех туров серии с
`homeDifficulty`/`awayDifficulty`; `RoundOpponents.of()` уже строит «клуб → соперники тура»;
`fixtureDifficultyProvider` уже красит уровень 1–5 цветом и подписью из `/config/`.
Что сделано:
- Новый экран `AppRoutes.fantasyFixtures` в ветке `AppRoutes.fantasy`: таблица клубы×туры на
  всю серию (не «3 вперёд», как у панели игрока — читает `FantasySeries.rounds` напрямую).
- Легенда шкалы (1–5, цвет, подпись) — из `fixtureDifficultyProvider`.
- Прокрутка по турам — полосами по 3, кнопки Previous/Next GW (решение kickoff 2026-09-29).
- Справочный блок «что такое FDR» — свой текст, три языка в ARB.
- Точка входа — с дома фэнтези, ЗАМЕНИЛА ссылку «Күнтізбе» (вела в таб «Матчи»,
  `home_screen.dart:215-217`); «Матчи» остаются доступны нижней навигацией.
Переиспользовано: `RoundOpponents`, `ScaleBadge`/`OpponentLabel`, `fixtureDifficultyProvider`,
`teamsProvider`, `leagueTimeProvider` (+ новый метод `LeagueTime.formatDate`). Бэкенд не тронут.
Матчить с adaptive/webview: не применимо — единственный мобильный контекст.
Критерии приёмки (все подтверждены на user-review, см. журнал):
- WHEN человек открывает сетку FDR THEN видит все клубы серии и сложность каждого клуба на
  каждый тур серии, а не только на 3 тура вперёд.
- WHEN сложности для клуба ещё нет (таблица сезона не набралась) THEN ячейка показывается без
  цвета, а не средним уровнем (тот же контракт, что у `DifficultyScale.of`).
- WHEN администратор двигает пороги `FixtureDifficultyLevel` в админке THEN цвет и число на
  сетке меняются вместе после следующего запроса `/config/` (без релиза).
- WHEN экран открыт офлайн, но `/fantasy/series/current/` был закеширован THEN сетка
  показывается из кеша с плашкой возраста данных (как остальные справочные экраны, §3.4).
Пайплайн:
- [x] kickoff — точка входа, раскладка прокрутки (2026-09-29)
- [x] metrics-baseline — переиспользован замер `pipeline.config.md` (27 848 448 Б, 2026-09-28)
- [x] implement — `mobile/lib/features/fantasy/fixture_difficulty_screen.dart`,
      `mobile/lib/features/fantasy/data/fixture_grid.dart`, роут, вход с дома, ARB kk/ru/en
- [x] figma-compare (skip — design_source: none)
- [x] devtools-verify (skip — mobile, не web)
- [x] pro-review — Approve, 0 находок (`checks/stage-1-pro-review.md`)
- [x] ds-parity — 2 minor: `LeagueTime.formatDate` починен; общий `ConfigLegend` отклонён
      (два вхождения — не абстракция по прецеденту проекта) (`checks/stage-1-ds-parity.md`)
- [x] dead-code (skip: нет признака)
- [x] i18n-sweep — 0 находок (`checks/stage-1-i18n-sweep.md`)
- [x] deps-audit (skip: нет признака)
- [ ] a11y (skip — MCP не подключён)
- [ ] responsiveness (skip — MCP не подключён)
- [x] user-review — на Android-эмуляторе (`qfl_pixel`), полный прогон на реальном стенде:
      обе полосы, легенда, пагинация на границах, ru-язык — приняты (2026-09-29)
- [x] commit: `QFL-W12b: сетка сложности соперника своим экраном` — готовится пользователем

Финальные цифры: `flutter analyze` — 0, `flutter test` — 697 passed / 1 skipped (было 684+1;
добавлено 12: `fixture_grid_test.dart` 4, `fixture_difficulty_screen_test.dart` 7,
`league_time_test.dart` +1 `formatDate`).

Журнал этапа:
- **2026-09-29, kickoff.** Полосы по 3 тура с Previous/Next GW. Точка входа — с дома,
  заменяет «Күнтізбе».
- **2026-09-29, stage-check.** pro-review Approve, i18n-sweep чисто, ds-parity 2 minor (1
  починен, 1 отклонён с обоснованием). Обнаружен и закрыт процессный пробел: реализация шла
  на `main`, переключился на `feature/QFL-W12b-fdr-price-list` до коммита.
- **2026-09-29, user-review.** Сборка на `qfl_pixel`, вход тестовым номером, полный прогон
  вручную (агентом) + сведён пользователю: обе полосы работают, границы полос блокируют кнопки
  верно, легенда и текст читаются на kk/ru. **Находка не по коду, а по данным стенда**: полоса 1
  показывает туры 1, 2, 23 вперемешку — у серии `start_round=23`, но `make seed-stand` намеренно
  завёл туры 1–2 как «два сыгранных тура для демо» (`--played-round 1 2`) в ТОЙ ЖЕ серии; тот же
  список `FantasySeries.rounds` уже используют другие экраны, это не новая проблема и не баг
  этого экрана. Пользователь принял этап, вопрос о фильтрации демо-туров на сетке не поднят —
  не блокирует closure.
