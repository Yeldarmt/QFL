# pro-review — QFL-W7, этап 6 (приём пуша во Flutter)

База сравнения: `git diff 395efa2` (коммит этапа 5) + untracked `mobile/lib/core/push/`,
`mobile/test/core/push/`, `mobile/test/support/fake_push.dart`,
`mobile/test/core/config/app_version_test.dart`.

## Что проверено
- Прочитаны целиком все изменённые/новые файлы: `core/push/*` (8 файлов), `core/auth/protected_paths.dart`,
  `core/api/interceptors/auth_interceptor.dart`, `core/auth/session_providers.dart`, `app.dart`,
  `core/config/app_config.dart`, `android/{app/build.gradle.kts,settings.gradle.kts}`,
  `ios/Runner/{Info.plist,Runner.entitlements,project.pbxproj,Base.lproj/Main.storyboard}`, три ARB,
  `pubspec.yaml`, все тесты этапа (`push_controller_test`, `push_host_test`, `push_notification_test`,
  `fake_push.dart`, `app_version_test`, обновлённый `protected_paths_test`, `app_harness.dart`).
- Сверено с бэкендом: ключи payload (`event/category/link/topic`) в `apps/devices/delivery.py:290-296`
  совпадают с разбором в `PushNotification.fromMessage`; формат ссылок в `push_events.py`
  (`qfl://fantasy`, `qfl://fantasy/points`, `qfl://matches/{id}`) совпадает с `AppRoutes` и
  `deepLinkLocation`; `services.py::register_device` — сверено поведение `push_settings` (слияние) vs
  `quiet_hours_*`/`favorite_team` (перезапись), заявленное в докстроке `deviceRegistration`.
  Сверено, что `Device.favorite_team` (гость) и `User.favoriteTeam` (профиль вошедшего,
  `favorite_club_selector.dart`) — разные поля разных моделей, конфликта перезаписи нет.
- `flutter analyze` — 0 замечаний. `flutter test` — 460 passed, 1 skipped (live-тест бэкенда), 0 failed.
- Подтверждена находка реализации про `flutter_timezone`: пакет 5.1.0 (`flutter_timezone.dart:22`)
  на `null` от платформенного канала кидает `ArgumentError`, а не `PlatformException` — код это ловит
  (`device_environment.dart`), и именно эта ветка реально исполняется в виджет-тестах
  (`push_host_test.dart` не подменяет `deviceEnvironmentProvider`, значит бьёт по настоящему каналу).
- Прогнан `./gradlew :app:tasks --all` без `google-services.json` — эксперимент не задался
  технически (окружение), поэтому вывод не использован; условное применение плагина
  (`if (file("google-services.json").exists())`) проверено чтением кода и уже подтверждено в
  журнале реализации отдельным прогоном с контрольной суммой — не переделывалось.
- Секреты (`google-services.json`, `GoogleService-Info.plist`) на диске есть (положены заказчиком),
  но не отслеживаются git (`git ls-files` пусто, `.gitignore:69-70` их ловит) — OK.
- CI (`mobile.yml`) действительно гоняет только `analyze`+`test`, без сборки — совпадает с
  примечанием журнала, что критерий R8 проверялся локально, не CI.

## Находки

🟡 Minor — `mobile/lib/core/auth/session_providers.dart:4` (новый импорт `push_providers.dart`)
  Проблема: этап замкнул цикл импортов между тремя core-модулями:
  `core/auth/session_providers.dart` → `core/push/push_providers.dart` →
  `core/push/push_controller.dart` → `core/router/app_router.dart` →
  `core/auth/session_providers.dart` (роутер уже импортировал `session_providers.dart` с этапа 3).
  До этого стека `core/auth` ни от кого из core не зависел — только на него ссылались.
  Dart и анализатор с циклом мирятся (`flutter analyze` — 0), рантайм-бага нет (Riverpod
  резолвит провайдеры лениво через `ref`, а не через порядок импортов), поэтому не блокер. Но это
  новая связанность на пустом месте: `core/auth` больше не независим от `core/push`/`core/router`,
  и вынести auth или push отдельным пакетом в будущем (например, при появлении второго
  Flutter-приложения) сегодняшний граф не позволит без правки.
  Фикс (не обязателен сейчас, стоит держать в уме): либо `SessionController` не импортирует
  `pushControllerProvider` напрямую, а дёргает переход через более узкий колбэк/интерфейс
  (`DeviceLifecycle` с методами `attach()/detach()`, реализуемый `PushController`, объявленный в
  `core/push`, но потребляемый `core/auth` через DI-абстракцию без импорта конкретного провайдера),
  либо `PushController.open()` не импортирует `app_router.dart` напрямую, а получает колбэк навигации
  через параметр/провайдер, объявленный в самом `core/push` и переопределяемый в `app.dart`.

⚪ Nit — `mobile/ios/Runner/Runner.entitlements:6` (`aps-environment` = `development`)
  Заметка не для этого этапа (iOS живой прогон блокирован платным Apple Developer аккаунтом,
  что зафиксировано в журнале), но стоит явно записать в раннбук недели 8: закоммиченное значение
  `development` корректно для отладочной сборки локальным ключом; при архивации/TestFlight
  Xcode обычно сам подставляет `production` по дистрибьюторскому профилю, но это стоит проверить
  глазами на первой релизной сборке, а не полагаться на автоматику молча — цена ошибки (пуши не
  доходят в проде) обнаруживается только на реальных устройствах.

Больше находок нет — адверсариально перепроверены и отброшены как несостоятельные:
race в `PushHost._show` после `dispose()` (отмена подписки в Dart синхронна для остановки
доставки, конкретный сценарий входа не строится); риск двойного `initState`/`start()` при
пересборке `QflApp` на смене языка (Flutter сохраняет `State` `PushHost` на том же слоте дерева,
плюс есть защитный guard `state != PushStatus.idle`); порча `Device.favorite_team` пустой
перезаписью при каждой `_register()` (поле сегодня никем не устанавливается, находка уже
осознанно задокументирована и передана в скоуп этапа 7).

## Вердикт

**Approve.** Реализация полностью закрывает критерии приёмки этапа: разрешение спрашивается
после первого кадра и не роняет экраны при отказе, токен уезжает с языком/таймзоной/версией,
обновление токена и смена языка переотправляют устройство без перезапуска, вход/выход правильно
привязывают и отвязывают устройство (с корректным порядком относительно стирания токенов),
диплинк из пуша идёт строго через существующий разбор (`deepLinkLocation`, без второго
парсера), пуш без адреса/с неизвестным адресом не роняет приложение, сборка без
`google-services.json` жива на уровне кода (Android — условный Gradle-плагин, iOS — известное и
явно принятое исключение). Три находки, вскрытые самой реализацией (заголовок аккаунта на
`/devices/`, `ArgumentError` вместо `PlatformException` у `flutter_timezone`, `includeIfNull` у
сгенерированного клиента), исправлены с регрессионными тестами. Единственное реальное
замечание — новый цикл импортов между `core/auth`/`core/push`/`core/router` — не влияет на
поведение и не блокирует мерж, отмечено на будущее.
