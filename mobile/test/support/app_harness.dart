import 'dart:convert';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
// `Override` живёт в `misc.dart`: основная библиотека Riverpod 3 его не
// экспортирует, хотя `ProviderScope.overrides` требует именно его.
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/api/qfl_api.dart';
import 'package:qfl/app.dart';
import 'package:qfl/core/analytics/analytics.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/push/device_environment.dart';
import 'package:qfl/core/push/push_messaging.dart';
import 'package:qfl/core/push/push_providers.dart';
import 'package:qfl/core/settings/push_preferences.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'fake_backend.dart';

/// Поднимает приложение целиком — с роутером, темой и локализацией.
///
/// Настройки задаются значениями, а не мокой: тесты проверяют поведение
/// первого запуска и переживание перезапуска, а это и есть содержимое
/// хранилища.
///
/// [backend] и [database] подменяют сеть и базу кеша. Подменяются они всегда,
/// даже когда тест проверяет не данные: стартовый экран приложения — «Матчи»,
/// и с первого кадра он ходит в API и в кеш. Без подмены такой тест стучался
/// бы на `localhost:8000` и вис на анимации спиннера, а `pumpAndSettle`
/// падал бы по таймауту. По умолчанию сети нет — экран сразу приходит в
/// состояние «нет соединения» и перестаёт что-либо ждать.
///
/// [tokens] задают сохранённый вход: без них приложение стартует так же, как
/// после установки, — фэнтези и лиги просят аккаунт.
///
/// [now] подменяет часы приложения. Нужен там, где тест проверяет обратный
/// отсчёт: настенное время `tester.pump` не двигает, и без подмены пауза
/// повтора кода в тесте не кончалась бы никогда.
///
/// [pushPreferences] задают последнее известное состояние настроек пушей —
/// то, что экран настроек показывает, не дожидаясь ответа бэкенда, и то, что
/// уезжает в теле каждой регистрации.
///
/// [push] подменяет канал пушей. Без него приложение поднимает настоящий
/// Firebase, которого в тестах нет: канал отвечает «не сконфигурирован», и
/// пуш-слой молчит — ровно как в сборке без `google-services.json`.
///
/// [environment] подменяет платформенные поля устройства. Без него платформа
/// теста контракту неизвестна (ни Android, ни iOS), и регистрация не уходит
/// вовсе — то есть тест про настройки пушей проверял бы молчание.
///
/// [analytics] подменяет отправитель событий §9. Без него события никуда не
/// уходят: живого Firebase в тестах нет, а тест, который их проверяет, даёт
/// сюда двойник и читает его список.
///
/// [overrides] — подмены, которых у харнесса нет своим параметром: их немного,
/// и каждая нужна одному-двум файлам. Так подменяются рендерер картинки и
/// канал шеринга (`core/share`): настоящий снимок требует кадров, которых в
/// виджет-тесте нет, а системного листа нет и подавно.
Future<SettingsStore> pumpApp(
  WidgetTester tester, {
  String? language,
  bool languagePromptSeen = true,
  FakeBackend? backend,
  CacheDatabase? database,
  TokenPair? tokens,
  DateTime Function()? now,
  PushMessaging? push,
  PushPreferences? pushPreferences,
  DeviceEnvironment? environment,
  Analytics? analytics,
  List<Override> overrides = const [],
}) async {
  final store = await _store(
    language: language,
    languagePromptSeen: languagePromptSeen,
    pushPreferences: pushPreferences,
  );
  await tester.pumpWidget(
    _app(
      store,
      await _tokenStore(tokens),
      backend: backend,
      database: database,
      now: now,
      push: push,
      environment: environment,
      analytics: analytics,
      overrides: overrides,
    ),
  );
  await tester.pumpAndSettle();
  return store;
}

/// Перезапускает приложение на том же хранилище.
///
/// Так проверяется, что выбор языка пережил закрытие приложения: состояние
/// Riverpod создаётся заново, а настройки остаются те же.
///
/// Дерево сначала сносится пустым виджетом, и это не формальность: если
/// пересобрать `ProviderScope` того же типа на том же месте, Flutter
/// переиспользует его элемент вместе с контейнером провайдеров — «перезапуск»
/// тогда проверял бы только то, что значение осталось в памяти.
Future<void> restartApp(
  WidgetTester tester,
  SettingsStore store, {
  FakeBackend? backend,
  CacheDatabase? database,
}) async {
  await tester.pumpWidget(const SizedBox.shrink());
  await tester.pumpWidget(
    _app(
      store,
      // Хранилище токенов открывается заново, а не переиспользуется: иначе
      // «пережил перезапуск» проверяло бы значение, оставшееся в памяти, а не
      // запись в защищённом хранилище.
      await TokenStore.open(),
      backend: backend,
      database: database,
    ),
  );
  await tester.pumpAndSettle();
}

Widget _app(
  SettingsStore store,
  TokenStore tokens, {
  required FakeBackend? backend,
  required CacheDatabase? database,
  DateTime Function()? now,
  PushMessaging? push,
  DeviceEnvironment? environment,
  Analytics? analytics,
  List<Override> overrides = const [],
}) {
  final api = backend ?? (FakeBackend(const {})..offline = true);
  final cache = database ?? _memoryDatabase();

  return ProviderScope(
    overrides: [
      settingsStoreProvider.overrideWithValue(store),
      tokenStoreProvider.overrideWithValue(tokens),
      apiProvider.overrideWith(
        (ref) => QflApi(
          createDio(
            currentLanguage: () => ref.read(languageProvider),
            tokens: ref.read(tokenStoreProvider),
            onSessionExpired: () =>
                ref.read(sessionProvider.notifier).expire(),
          )..httpClientAdapter = api,
        ),
      ),
      cacheDatabaseProvider.overrideWithValue(cache),
      // Аналитика молчит по умолчанию: живого Firebase в тестах нет. Тест,
      // проверяющий события, передаёт свой двойник параметром, а не через
      // [overrides]: Riverpod 3 запрещает подменять один провайдер дважды в
      // одном контейнере, и вторая подмена валила бы тест ассертом.
      analyticsProvider.overrideWithValue(analytics ?? const SilentAnalytics()),
      if (now != null) clockProvider.overrideWithValue(now),
      if (push != null) pushMessagingProvider.overrideWithValue(push),
      if (environment != null)
        deviceEnvironmentProvider.overrideWithValue(environment),
      // Последними: подмена теста обязана перекрывать общую, а не спорить с
      // ней порядком объявления.
      ...overrides,
    ],
    child: const QflApp(),
  );
}

/// База кеша в памяти — она живёт ровно один тест.
CacheDatabase _memoryDatabase() {
  // Drift предупреждает о втором экземпляре базы в процессе: он защищает от
  // двух подключений к одному файлу. Здесь у каждого теста своя база в
  // памяти, гонки невозможны, а предупреждение забивает вывод.
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
  final database = CacheDatabase(NativeDatabase.memory());
  addTearDown(database.close);
  return database;
}

/// Защищённое хранилище теста: пустое или с сохранённой парой.
Future<TokenStore> _tokenStore(TokenPair? tokens) async {
  FlutterSecureStorage.setMockInitialValues({
    if (tokens != null) 'auth.access': tokens.access,
    if (tokens != null) 'auth.refresh': tokens.refresh,
  });
  return TokenStore.open();
}

Future<SettingsStore> _store({
  required String? language,
  required bool languagePromptSeen,
  PushPreferences? pushPreferences,
}) async {
  SharedPreferences.setMockInitialValues({
    'settings.language': ?language,
    'settings.language_prompt_seen': languagePromptSeen,
    if (pushPreferences != null)
      'settings.push': jsonEncode(pushPreferences.toJson()),
  });
  return SettingsStore(await SharedPreferences.getInstance());
}
