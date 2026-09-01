# QFL-W6 · этап 2 · pro-review — Сессия: хранилище токенов, интерсептор, guard роутера

База: `git diff 84a9908 -- mobile/` + untracked (token_store.dart, protected_paths.dart,
session_providers.dart, account_guard.dart, auth_interceptor.dart, sign_in_screen.dart, тесты).

## Проверено

- Каждый изменённый/новый файл прочитан целиком (не только хунки).
- `flutter analyze` — чисто (0 issues), `flutter test` — 247 passed, 1 skipped (было 175+1 —
  прирост от новых тестов, регрессий нет).
- Список `protected_paths.dart` сверен построчно с бэкендом: `grep permission_classes` по
  `backend/apps/accounts/views.py` и `backend/apps/fantasy/views.py` — ровно 8 `IsAuthenticated`
  вью (`MeView`, `MyTeamView`, `MyTeamSquadView`, `MyTeamChipView`, `RoundPointsView`,
  `LeagueListCreateView`, `LeagueJoinView`, `LeagueStandingsView`), все восемь путей совпадают с
  регэкспами; `PlayerPriceListView`/`SeriesCurrentView` (`AllowAny`) корректно вне списка.
  Расхождений нет.
- `SIMPLE_JWT` в `backend/config/settings/base.py` — ротация без чёрного списка, старый
  `refresh` дослуживает срок (90 дней). Это меняет оценку риска «потеря нового refresh»: при
  падении записи нового `refresh` старый на диске остаётся рабочим ещё долго — катастрофы из-за
  порядка `access`/`refresh` в `TokenStore.save()` не строится, отдельным finding не поднимаю.
- `TokenPair.toString()` (freezed) действительно печатает оба поля целиком — подтверждено по
  сгенерированному `token_pair.freezed.dart`. По коду этапа: наружу в виджеты/провайдеры уходит
  только `bool` (`sessionProvider`), сырой `TokenPair` в `debugPrint`/дерево виджетов не найден
  (в проде). В `test/support/app_harness.dart` он используется только как параметр тестового
  хелпера — не прод-путь.
- Дедуп с этапом 1: `AccountGuard`/`_AccountRequiredView` переиспользует существующий
  `StatusView` (не копирует `LoadFailureView` и не заводит параллельный виджет-обёртку) —
  дублирования нет.
- Проверил семантику `Dio.fetch()` по исходникам пакета (`dio-5.11.0/lib/src/dio_mixin.dart`,
  метод `fetch<T>`) — см. Minor ниже.

## Находки

🟡 Minor
- `mobile/lib/core/api/interceptors/auth_interceptor.dart:85-88` — комментарий неверно описывает
  поведение `dio.fetch()`.
  Проблема: комментарий утверждает «`fetch` уходит сразу в транспорт, минуя интерсепторы» — это
  не так: `Dio.fetch<T>()` (в отличие от `HttpClientAdapter.fetch`) — ровно то место, где Dio
  прогоняет полную цепочку request/response/error интерсепторов (подтверждено по исходнику
  `dio-5.11.0/lib/src/dio_mixin.dart:418`). На повторе `LanguageInterceptor.onRequest` и
  `AuthInterceptor.onRequest` реально выполняются ещё раз (не «мимо»), и `Accept-Language`
  пересчитывается заново, а не «несёт то, что проставили на первой попытке», как написано в
  комментарии. Сейчас это не ломает поведение — `_retriedKey` в `options.extra` защищает от
  повторного цикла обновления при повторном 401 на ретрае, а `Authorization` перезаписывается тем
  же новым токеном (значение совпадает). Но неверная ментальная модель в комментарии на
  security-критичном файле рискует привести к реальному багу при следующей правке (например,
  если кто-то добавит в `onRequest` побочный эффект вроде nonce/счётчика, рассчитывая, что ретрай
  его не заденет).
  Фикс: поправить комментарий — `dio.fetch()` **проходит** всю цепочку интерсепторов заново (это
  и есть штатный способ ретрая в Dio), поэтому `Authorization` и `_retriedKey` предзаполняются на
  `options` вручную не для обхода интерсепторов, а для идемпотентности при их повторном проходе.

## Вердикт

**Approve with comments.**

Реализация аккуратная и адверсариально устойчивая: список защищённых путей сверен с бэкендом и
совпадает 1:1, обновление токена по 401 корректно схлопывает параллельную волну в один запрос
(проверено тестом с `Future.wait` из трёх одновременных 401), различает отказ обновления (стирает
сессию) от офлайна/5xx (сохраняет токены — не гоняет пользователя на SMS-вход зря), `TokenPair` не
утекает в виджеты/логи, `AccountGuard` переиспользует существующий `StatusView` вместо нового
виджета. Единственное замечание — неточный комментарий про семантику `Dio.fetch()`, не блокирует
мерж, стоит поправить с этим же PR или обозначить TODO.

Тесты и `flutter analyze` пройдены (247 passed/1 skipped, 0 issues) — состояние рабочего дерева
на момент проверки (этап не закоммичен).
