# Dead code — QFL-W3, этап 4 «Экран „Матчи“ и офлайн-срез»

База сравнения: рабочее дерево vs `232b40b` (`git diff HEAD -- mobile` + неотслеживаемые
файлы из `git status --short`, область — `mobile/lib/core/cache/`, `mobile/lib/core/time/`,
`mobile/lib/core/widgets/status_view.dart`, `mobile/lib/features/matches/**`, `mobile/test/**`).

Итог: **0 удалить / 0 под вопросом.** Осиротевшего кода от этого этапа не найдено.

## Что проверено (по каждому месту, которое этап заменял)

1. **`ComingSoonView` → обёртка над `StatusView`.**
   Диф `coming_soon_view.dart`: убран прямой `Column`/`Padding` с `AppSpacing.xxl`,
   заменён на вызов `StatusView(icon:, title:, body:)`. Проверено:
   - `AppSpacing.xxl` не осиротел — используется в `status_view.dart:39` (перекочевал вместе
     с вёрсткой, а не продублирован).
   - Сам `ComingSoonView` не стал мёртвым: 3 живых вызова —
     `standings_screen.dart:13`, `leagues_screen.dart:13`, `fantasy_screen.dart:13`.
   - `comingSoonTitle`/`comingSoonBody` (ARB-ключи этапа 3) читаются из `coming_soon_view.dart:22-23` — не осиротели.
   - Как проверено: grep по `mobile/lib` и `mobile/test` на каждый символ, `flutter analyze` — 0 замечаний (в т.ч. `unused_import`/`unused_element`, которые входят в `very_good_analysis`).

2. **`RecordingAdapter` (этап 2) рядом с новым `FakeBackend`.**
   `grep -rln RecordingAdapter mobile/lib mobile/test` → используется в
   `test/core/config/config_provider_test.dart`, `test/core/api/api_client_test.dart`,
   плюс импортируется в `test/support/fake_backend.dart`. `FakeBackend` — независимая
   реализация `HttpClientAdapter` (не обёртка над `RecordingAdapter`, судя по её докстрингу:
   «в отличие от `RecordingAdapter`, который отдаёт один ответ на любой запрос…»).
   Оба класса используются по разным тестовым сценариям (один ответ vs маршрутизация по путям) —
   ни один не осиротел из-за появления второго.

3. **`retry_policy.dart`: `retryNetworkFailures` рядом с новым `noAutomaticRetry`.**
   - `retryNetworkFailures` — используется в `core/config/config_provider.dart:22` и
     покрыт тестами в `config_provider_test.dart`.
   - `noAutomaticRetry` — используется дважды в новом `matches_providers.dart:74,138`.
   Обе функции применяются, ни одна не заменила другую.

4. **13 новых ARB-ключей.** Сверены по всем трём локалям (`app_ru.arb`/`app_kk.arb`/`app_en.arb` — идентичный набор ключей) и по коду:
   `roundLabel`, `matchMinute`, `matchTimeTbd`, `dataAsOf`, `offlineTitle`, `offlineBody`,
   `loadErrorTitle`, `loadErrorBody`, `retry`, `calendarEmptyTitle`, `calendarEmptyBody`,
   `scheduleTbdTitle`, `scheduleTbdBody` — каждый имеет ≥1 живой callsite в `mobile/lib`
   (`matches_screen.dart`, `data_age_banner.dart`, `match_card.dart`, `round_strip.dart`).
   Ключи этапа 3 (`comingSoonTitle/Body`, `navMatches` и др.) не задеты — см. п.1.
   Также подтверждено: `matchMinute` намеренно внесён в whitelist непереводимых строк
   в `arb_completeness_test.dart` (число + международный штрих) — это не пропуск локализации.

5. **`MatchesScreen`: заглушка → настоящий экран.**
   Полная замена тела (`ComingSoonView` → `_Calendar`/Riverpod-дерево). Все новые файлы,
   на которые он ссылается, — не пере-используемые остатки, а новые модули, вся публичная
   поверхность которых имеет живые callsite'ы:
   - `matches_providers.dart` (`roundsProvider`, `visibleRoundProvider`, `selectedRoundProvider`,
     `roundMatchesProvider`, `liveMatchesProvider`) — используются в `matches_screen.dart`.
   - `data/matches_repository.dart` (`MatchesRepository`) — используется в `matches_providers.dart`
     и в `test/live/backend_smoke_test.dart`, `test/features/matches/matches_repository_test.dart`.
   - `data/live_overlay.dart` (`applyLiveOverlay`), `data/live_polling.dart` — используются в
     `matches_screen.dart`/`matches_providers.dart` и покрыты тестами.
   - `widgets/{data_age_banner,match_card,round_strip}.dart` — все три импортированы и
     отрисовываются в `matches_screen.dart`.
   - `core/cache/*` (`CacheDatabase`, `ResponseCache`, `Cached<T>`, `cache_providers.dart`) —
     используются в `matches_repository.dart`, `cache_providers.dart`, `app_harness.dart`,
     плюс профильные тесты в `test/core/cache/`.
   - `core/time/{league_time,time_providers}.dart` — используются в `data_age_banner.dart`,
     `match_card.dart`, покрыты `test/core/time/league_time_test.dart`.
   - Веб-ассеты `mobile/web/sqlite3.wasm`, `mobile/web/drift_worker.js` — на них есть ссылки
     по строковым путям в `cache_database.dart:77-78` (`Uri.parse('sqlite3.wasm')`,
     `Uri.parse('drift_worker.js')`), не мёртвые ассеты.

## Как проверено (сводно)
- `grep -rn` по `mobile/lib` и `mobile/test` на каждый рассматриваемый символ/ключ/ассет.
- `flutter analyze` (very_good_analysis) в `mobile/` — 0 замечаний, в частности не сработали
  `unused_import`, `unused_element`, `unused_field` — независимое подтверждение отсутствия
  осиротевших приватных символов в изменённых/новых файлах.
- Диффы каждого модифицированного файла прочитаны построчно на предмет недостижимых веток
  (`git diff HEAD -- <file>` для `coming_soon_view.dart`, `matches_screen.dart`, `retry_policy.dart`,
  `app_harness.dart`, `arb_completeness_test.dart`, `backend_smoke_test.dart`, ARB-файлов, `pubspec.yaml`).

## Под вопросом
— (пусто; всё, что смотрели, подтвердилось за разумное время).

## Осознанно оставлено
- `ComingSoonView` (`core/widgets/coming_soon_view.dart`) — не удалён и не должен: используется
  экранами `standings`, `leagues`, `fantasy`, которые этот этап не трогал.
- `RecordingAdapter` (`test/support/recording_adapter.dart`) — легаси-хелпер этапа 2, живой:
  используется там, где нужен один статичный ответ, тогда как `FakeBackend` — там, где нужна
  маршрутизация по путям и последовательности ответов. Сосуществование намеренное, не дублирование.
- `retryNetworkFailures` — не заменён `noAutomaticRetry": первый обслуживает конфиг-провайдер
  (общий, с автоповтором), второй — экраны матчей, где автоповтор явно нежелателен (см. докстринг
  в `retry_policy.dart`). Разные политики для разных сценариев, обе нужны.
