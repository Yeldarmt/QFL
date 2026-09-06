# pro-review — этап 9 (QFL-W7)

База: `git diff 7cddb61` (коммит этапа 8) → рабочее дерево. Контексты: backend
(`config/api_views.py`, `config/settings/base.py`, `tests/test_api_reference.py`), mobile
(`core/{analytics,firebase,update,monitoring}/` + правки push/auth/settings/share/fantasy/leagues +
`app.dart`/`main.dart`), контракт (`docs/openapi.yaml`, `api/models/config.dart` — не ревьюились,
генерируемые).

## Находки

🔴 Critical: 0
🟠 Major: 1
🟡 Minor: 1
⚪ Nit: 1

---

🟠 **Major** — `mobile/lib/main.dart:11-38` — Sentry не покрывает старт до `runApp`
Проблема: `runWithSentry` (а с ним и `FlutterError.onError`/зона Sentry) оборачивает только
`() => runApp(...)`. `WidgetsFlutterBinding.ensureInitialized()`, `SharedPreferences.getInstance()`
и, главное, `TokenStore.open()` выполняются ДО вызова `runWithSentry` — то есть вне зоны, которую
ставит `SentryFlutter.init`. `TokenStore.open()` читает `flutter_secure_storage`
(`token_store.dart:32`), а это ровно тот платформенный канал, на котором Android Keystore
исторически падает `PlatformException` после сброса блокировки экрана/смены прошивки — то есть
именно нативный сбой на старте, ради которого секцию и подключали (§7). Комментарий в файле прямо
заявляет обратное («Sentry оборачивает запуск... иначе бы ловились одни ошибки старта»), но по
факту двух асинхронных вызовов перед ним это не покрывает: авария здесь крашит приложение до того,
как Sentry вообще узнал о своём существовании, и уходит непойманной.
Сценарий: повреждённый Keystore на Android (реальный, задокументированный класс багов
`flutter_secure_storage`) → `TokenStore.open()` бросает → `main()` падает до `runWithSentry` →
крэш не долетает до Sentry, хотя весь смысл этапа — увидеть именно такие аварии.
Фикс: перенести `WidgetsFlutterBinding.ensureInitialized()` и оба `await` внутрь `appRunner`,
переданного в `runWithSentry`, по образцу официального рецепта Sentry Flutter:
```dart
Future<void> main() async {
  await runWithSentry(() async {
    WidgetsFlutterBinding.ensureInitialized();
    final prefs = await SharedPreferences.getInstance();
    final tokens = await TokenStore.open();
    runApp(
      ProviderScope(
        overrides: [
          settingsStoreProvider.overrideWithValue(SettingsStore(prefs)),
          tokenStoreProvider.overrideWithValue(tokens),
        ],
        child: const QflApp(),
      ),
    );
  });
}
```

---

🟡 **Minor** — `mobile/test/core/push/push_controller_test.dart:29-31` — двойной пустой перенос строки после блока импортов (косметика, `dart format` уберёт сам; не блокер).

---

⚪ **Nit** — `mobile/lib/core/update/app_version.dart` — докстрока называет решение kickoff 2 так, будто константа заводится заново, хотя по факту переиспущена этапом 6 (`AppConfig.appVersion`) — сам код это тут же и признаёт следующим абзацем, так что расхождения нет, просто чуть избыточная подводка.

## Что проверено (адверсариально, каждый файл целиком)

- **Дедуп событий/аналитики**: `core/analytics/` — единственный отправитель в проекте
  (`grep FirebaseAnalytics` — только внутри `core/analytics/`); `PushAnalytics`/`SilentPushAnalytics`/
  `pushAnalyticsProvider`/`RecordingPushAnalytics` удалены целиком, ссылок не осталось
  (`grep` по `mobile/lib` и `mobile/test` — пусто).
- **15 событий §9** — сверены поимённо с `analytics_event_test.dart` и найдены все точки вызова
  (`grep "AnalyticsEvent\."`): `app_open` (`app.dart`), `onboarding_completed`/`language_selected`
  (`settings_providers.dart`), `registration_completed` (`session_providers.dart`), `squad_created`/
  `chip_used` (`my_team_providers.dart`), `squad_saved`/`transfer_made`/`captain_changed`
  (`squad_draft_providers.dart`), `league_created`/`league_joined` (`leagues_providers.dart`),
  `invite_shared` (`share_service.dart`), `points_screen_opened` (`points_screen.dart`),
  `push_received`/`push_opened` (`push_controller.dart`). Ни одного пропущенного, ни одной копии.
- **Радиус изменённых сигнатур**: `joinLeague(code, {required via})` и `shareText/shareCard(...,
  {required surface})` добавили обязательные параметры — проверены ВСЕ вызовы в `mobile/lib`
  (`grep`), все обновлены, «осиротевших» вызовов нет.
- **Политика PII Sentry**: построчно сверены `SECRET_KEY_PARTS`/`SECRET_KEYS` в
  `backend/config/sentry.py` (не менялся в этом этапе — подтверждено `git diff`) и
  `secretKeyParts`/`secretKeys` в `sentry_scrub.dart` — списки идентичны; тест
  `sentry_scrub_test.dart` читает исходник бэкенда напрямую и провалится при расхождении.
  `backend/config/sentry.py` действительно не тронут этим этапом (только упомянут в комментариях).
- **Force-update**: `isUpdateRequired` — разбор версии, длины, build/pre-release суффиксы,
  fail-open на мусоре — прогнан по тестам `version_compare_test.dart`; гейт
  (`updateRequiredProvider`/`UpdateGate`) читает `configProvider` cache-first без гейта старта, как
  и заявлено; кнопка скрывается при пустом `storeUrl*` (backend отдаёт `""`, не `null` — сериализатор,
  тест, генерируемая модель и фикстуры согласованы).
- **Контракт**: `docs/openapi.yaml` (`store_url_ios`/`store_url_android`, оба в `required`) и
  `mobile/lib/api/models/config.dart` synced; `make schema`/`make gen-api` эффект виден в дифе.
- **`AppConfig.appVersion`**: подтверждено, что это переиспользование этапа 6, а не новая
  константа — `test/core/config/app_version_test.dart` не тронут этим дифом, дубля не создано.
- Прочитаны целиком: все файлы `core/analytics/`, `core/firebase/`, `core/update/`,
  `core/monitoring/`, а также все изменённые файлы push/auth/settings/share/fantasy/leagues,
  `app.dart`, `main.dart`, backend `api_views.py`/`settings/base.py`/`test_api_reference.py`,
  все затронутые тесты и фикстуры.

## Вердикт

**Approve with comments.** Этап методично и тщательно реализован: дедуп аналитики и Firebase-подъёма
сделан корректно, PII-политика Sentry поддерживается тестом-стражем от расхождения с бэкендом,
force-update разобран по всем крайним случаям (fail-open, версии с суффиксами, пустой адрес стора),
контракт синхронен с генерируемым клиентом. Единственный реальный риск — Major про `main.dart`:
до фикса Sentry не увидит аварию на самом старте (ровно там, где нативные платформенные каналы падают
чаще всего), что подрывает основную цель этапа для этого класса сбоев. Остальное — минорная косметика.
