import 'dart:convert';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/analytics/analytics.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/push/push_controller.dart';
import 'package:qfl/core/push/push_notification.dart';
import 'package:qfl/core/push/push_providers.dart';
import 'package:qfl/core/settings/push_preferences.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fake_push.dart';

const _devicesPath = '/api/v1/devices/';
const _detachPath = '/api/v1/devices/detach/';

const Map<String, Object?> _deviceResponse = {
  'id': 1,
  'push_token': 'fcm-token-1',
  'platform': 'android',
  'is_active': true,
  'is_linked_to_account': false,
  'app_version': '1.0.0',
  'language': 'kk',
  'timezone': 'Asia/Almaty',
  'quiet_hours_start': null,
  'quiet_hours_end': null,
  'push_settings': <String, bool>{},
  'favorite_team': null,
};

void main() {
  test('без конфигурации Firebase пуш-слой молчит, а не падает', () async {
    final backend = _backend();
    final messaging = FakePushMessaging(configured: false);
    final container = await _container(backend: backend, messaging: messaging);

    await container.read(pushControllerProvider.notifier).start();

    expect(container.read(pushControllerProvider), PushStatus.unavailable);
    expect(backend.requestsTo(_devicesPath), 0);
  });

  test('отказ в разрешении не регистрирует устройство', () async {
    final backend = _backend();
    final messaging = FakePushMessaging(permitted: false);
    final container = await _container(backend: backend, messaging: messaging);

    await container.read(pushControllerProvider.notifier).start();

    expect(container.read(pushControllerProvider), PushStatus.denied);
    expect(backend.requestsTo(_devicesPath), 0);
  });

  test('токен уезжает с языком, таймзоной и версией приложения', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
      language: AppLanguage.ru,
    );

    await container.read(pushControllerProvider.notifier).start();

    expect(container.read(pushControllerProvider), PushStatus.ready);
    expect(_lastBody(backend, _devicesPath), {
      'push_token': 'fcm-token-1',
      'platform': 'android',
      'app_version': AppConfig.appVersion,
      'language': 'ru',
      'timezone': 'Asia/Almaty',
      'quiet_hours_start': null,
      'quiet_hours_end': null,
      // Пустая карта, а не `null`: `DictField` бэкенда отвечает на `null`
      // кодом 400, то есть регистрация не проходила бы вовсе.
      'push_settings': <String, dynamic>{},
      'favorite_team': null,
    });
  });

  test('таймзону, которой платформа не дала, не отправляем', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
      environment: FakeDeviceEnvironment(zone: null),
    );

    await container.read(pushControllerProvider.notifier).start();

    expect(_lastBody(backend, _devicesPath)['timezone'], isNull);
  });

  test('обновлённый FCM токен доезжает без перезапуска', () async {
    final backend = _backend();
    final messaging = FakePushMessaging();
    final container = await _container(backend: backend, messaging: messaging);

    await container.read(pushControllerProvider.notifier).start();
    messaging.refreshToken('fcm-token-2');
    await pumpEventQueue();

    expect(backend.requestsTo(_devicesPath), 2);
    expect(_lastBody(backend, _devicesPath)['push_token'], 'fcm-token-2');
  });

  test('смена языка интерфейса переотправляет устройство', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
    );

    await container.read(pushControllerProvider.notifier).start();
    await container.read(languageProvider.notifier).change(AppLanguage.en);
    await pumpEventQueue();

    expect(backend.requestsTo(_devicesPath), 2);
    expect(_lastBody(backend, _devicesPath)['language'], 'en');
  });

  test('пуш в открытом приложении доходит до экрана и до аналитики', () async {
    final backend = _backend();
    final messaging = FakePushMessaging();
    final analytics = FakeAnalytics();
    final container = await _container(
      backend: backend,
      messaging: messaging,
      analytics: analytics,
    );
    final controller = container.read(pushControllerProvider.notifier);

    await controller.start();
    final shown = controller.inAppPushes.first;
    const push = PushNotification(
      event: 'favorite_team_goal',
      category: 'favorite_team_goal',
      title: 'Гол: Қайрат',
      body: '1:0',
      link: 'qfl://matches/42',
    );
    messaging.arrive(push);

    expect(await shown, push);
    expect(analytics.names, ['push_received']);
    expect(
      analytics.parametersOf('push_received'),
      {'category': 'favorite_team_goal'},
    );
  });

  test('выход из аккаунта отвязывает устройство ДО стирания пары', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
      tokens: const TokenPair(access: 'access-1', refresh: 'refresh-1'),
    );

    await container.read(pushControllerProvider.notifier).start();
    await container.read(sessionProvider.notifier).signOut();

    expect(_lastBody(backend, _detachPath), {'push_token': 'fcm-token-1'});
    // Заголовок — то самое, ради чего отвязка идёт первой: после стирания
    // пары запрос ушёл бы без аккаунта, и бэкенд не нашёл бы, что отвязывать.
    final detach = backend.requests.lastWhere((r) => r.path == _detachPath);
    expect(detach.headers['Authorization'], 'Bearer access-1');
    expect(container.read(sessionProvider), isFalse);
  });

  test('вход перерегистрирует устройство уже с аккаунтом', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
    );

    await container.read(pushControllerProvider.notifier).start();
    await container
        .read(sessionProvider.notifier)
        .signIn(const TokenPair(access: 'access-2', refresh: 'refresh-2'));

    expect(backend.requestsTo(_devicesPath), 2);
    final register = backend.requests.lastWhere((r) => r.path == _devicesPath);
    expect(register.headers['Authorization'], 'Bearer access-2');
  });

  test('отказ бэкенда в регистрации не ломает пуш-слой', () async {
    final backend = _backend()..failing.add(_devicesPath);
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
    );

    await container.read(pushControllerProvider.notifier).start();

    expect(container.read(pushControllerProvider), PushStatus.ready);
  });

  test('без аккаунта выход устройство не отвязывает', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(configured: false),
    );

    await container.read(pushControllerProvider.notifier).start();
    await container.read(sessionProvider.notifier).signOut();

    // Токена нет — отвязывать нечего, и запроса быть не должно.
    expect(backend.requestsTo(_detachPath), 0);
  });

  test('сохранённые тихие часы и клуб гостя уезжают КАЖДОЙ регистрацией',
      () async {
    // Регрессия на молчаливое стирание: сгенерированный клиент кладёт в тело
    // все поля модели, а `services.py:81` пишет присланное как есть — то есть
    // регистрация без зеркала обнуляла бы `quiet_hours_*` и `favorite_team`
    // при каждом старте приложения.
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
      preferences: const PushPreferences()
          .withCategories({PushCategoryKey.lineups: false})
          .withQuietHours(start: 22 * 60, end: 8 * 60)
          .withFavoriteTeam(7),
    );

    await container.read(pushControllerProvider.notifier).start();

    final body = _lastBody(backend, _devicesPath);
    expect(body['quiet_hours_start'], '22:00');
    expect(body['quiet_hours_end'], '08:00');
    expect(body['favorite_team'], 7);
    expect(body['push_settings'], {'lineups': false});
  });

  test('ответ бэкенда становится новым состоянием тумблеров', () async {
    // Тумблер, выключенный со второго телефона того же человека, иначе так и
    // остался бы здесь включённым: источник истины — бэкенд.
    final backend = FakeBackend({
      _devicesPath: <String, Object?>{
        ..._deviceResponse,
        'push_settings': const {'my_players_points': false},
        'quiet_hours_start': '23:30:00',
        'quiet_hours_end': '07:00:00',
      },
      _detachPath: _deviceResponse,
    });
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
    );

    await container.read(pushControllerProvider.notifier).start();

    final preferences = container.read(pushPreferencesProvider);
    expect(preferences.isOn(PushCategoryKey.myPlayersPoints), isFalse);
    expect(preferences.isOn(PushCategoryKey.lineups), isTrue);
    expect(preferences.quietStartMinutes, 23 * 60 + 30);
    expect(preferences.quietEndMinutes, 7 * 60);
  });

  test('правка тумблера уезжает на бэкенд', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
    );
    final controller = container.read(pushControllerProvider.notifier);
    await controller.start();

    final saved = await controller.savePreferences(
      const PushPreferences().withCategories({
        PushCategoryKey.favoriteTeamGoals: false,
      }),
    );

    expect(saved, isTrue);
    expect(
      _lastBody(backend, _devicesPath)['push_settings'],
      {'favorite_team_goals': false},
    );
  });

  test('без сети правка остаётся локально, а экран узнаёт об отказе', () async {
    final backend = _backend();
    final container = await _container(
      backend: backend,
      messaging: FakePushMessaging(),
    );
    final controller = container.read(pushControllerProvider.notifier);
    await controller.start();
    backend.failing.add(_devicesPath);

    final saved = await controller.savePreferences(
      const PushPreferences().withCategories({PushCategoryKey.lineups: false}),
    );

    expect(saved, isFalse);
    // Правка, сделанная в самолёте, обязана дожить до сети.
    expect(
      container.read(pushPreferencesProvider).isOn(PushCategoryKey.lineups),
      isFalse,
    );
  });

  test('без разрешения правка копится и уходит первой регистрацией', () async {
    // Отказавшему в разрешении устройство не регистрируется вовсе (токена
    // нет), но настройки у него есть — и они не должны пропадать.
    final backend = _backend();
    final messaging = FakePushMessaging(permitted: false);
    final container = await _container(backend: backend, messaging: messaging);
    final controller = container.read(pushControllerProvider.notifier);
    await controller.start();

    final saved = await controller.savePreferences(
      const PushPreferences().withQuietHours(start: 22 * 60, end: 8 * 60),
    );

    expect(saved, isFalse);
    expect(backend.requestsTo(_devicesPath), 0);
    expect(container.read(pushPreferencesProvider).hasQuietHours, isTrue);
  });
}

FakeBackend _backend() => FakeBackend(const {
  _devicesPath: _deviceResponse,
  _detachPath: _deviceResponse,
});

Map<String, Object?> _lastBody(FakeBackend backend, String path) {
  final request = backend.requests.lastWhere((r) => r.path == path);
  final data = request.data;
  return jsonDecode(jsonEncode(data)) as Map<String, Object?>;
}

Future<ProviderContainer> _container({
  required FakeBackend backend,
  required FakePushMessaging messaging,
  FakeDeviceEnvironment? environment,
  FakeAnalytics? analytics,
  TokenPair? tokens,
  AppLanguage language = AppLanguage.kk,
  PushPreferences? preferences,
}) async {
  SharedPreferences.setMockInitialValues({
    'settings.language': language.code,
    if (preferences != null)
      'settings.push': jsonEncode(preferences.toJson()),
  });
  FlutterSecureStorage.setMockInitialValues({
    if (tokens != null) 'auth.access': tokens.access,
    if (tokens != null) 'auth.refresh': tokens.refresh,
  });
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
  final cache = CacheDatabase(NativeDatabase.memory());
  addTearDown(cache.close);

  final container = ProviderContainer(
    overrides: [
      settingsStoreProvider.overrideWithValue(
        SettingsStore(await SharedPreferences.getInstance()),
      ),
      tokenStoreProvider.overrideWithValue(await TokenStore.open()),
      cacheDatabaseProvider.overrideWithValue(cache),
      apiProvider.overrideWith(
        (ref) => QflApi(
          createDio(
            currentLanguage: () => ref.read(languageProvider),
            tokens: ref.read(tokenStoreProvider),
            onSessionExpired: () => ref.read(sessionProvider.notifier).expire(),
          )..httpClientAdapter = backend,
        ),
      ),
      pushMessagingProvider.overrideWithValue(messaging),
      deviceEnvironmentProvider.overrideWithValue(
        environment ?? FakeDeviceEnvironment(),
      ),
      analyticsProvider.overrideWithValue(
        analytics ?? const SilentAnalytics(),
      ),
    ],
  );
  addTearDown(container.dispose);
  return container;
}
