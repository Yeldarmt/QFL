import 'package:drift/native.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/recording_adapter.dart';

const Map<String, Object?> configBody = {
  'min_app_version': '1.0.0',
  'store_url_ios': '',
  'store_url_android': '',
  'club_logos_enabled': true,
  'club_kit_images_enabled': true,
  'apple_sign_in_enabled': false,
  'telegram_client_id': '',
  'telegram_sign_in_platforms': <String>[],
  'player_photos_enabled': true,
  'languages': ['kk', 'ru', 'en'],
  'default_language': 'kk',
  'timezone': 'Asia/Almaty',
  'tournament': null,
  'current_season': 2026,
  'current_round': 22,
  'rounds_total': 26,
  'standing_zones': <Map<String, dynamic>>[],
  'fixture_difficulty': <Map<String, dynamic>>[],
};

Future<ProviderContainer> containerWith(
  RecordingAdapter adapter, {
  CacheDatabase? database,
}) async {
  SharedPreferences.setMockInitialValues({});
  final prefs = await SharedPreferences.getInstance();
  // Конфиг с этапа 5 кешируется, поэтому провайдеру нужна база: без подмены
  // он полез бы в каталог приложения, которого в тестах нет.
  final cache = database ?? CacheDatabase(NativeDatabase.memory());
  if (database == null) addTearDown(cache.close);

  final container = ProviderContainer(
    overrides: [
      settingsStoreProvider.overrideWithValue(SettingsStore(prefs)),
      cacheDatabaseProvider.overrideWithValue(cache),
      apiProvider.overrideWith((ref) {
        final dio = createDio(
          currentLanguage: () => ref.read(languageProvider),
        )..httpClientAdapter = adapter;
        return QflApi(dio);
      }),
    ],
  );
  addTearDown(container.dispose);
  return container;
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  group('провайдер /config/', () {
    test('разбирает ответ в типизированную модель', () async {
      final container = await containerWith(RecordingAdapter(body: configBody));

      final config = await container.read(configProvider.future);

      expect(config.value.currentSeason, 2026);
      expect(config.value.currentRound, 22);
      expect(config.value.languages, ['kk', 'ru', 'en']);
    });

    test('запрос уходит на текущем языке', () async {
      final adapter = RecordingAdapter(body: configBody);
      final container = await containerWith(adapter);

      await container.read(configProvider.future);

      expect(adapter.lastRequest.headers['Accept-Language'], 'kk');
    });

    test('смена языка перезапрашивает конфиг', () async {
      // Название турнира и названия зон бэкенд отдаёт локализованными,
      // поэтому оставить прежний ответ после переключения языка нельзя.
      final adapter = RecordingAdapter(body: configBody);
      final container = await containerWith(adapter);
      await container.read(configProvider.future);
      // Подписка держит провайдер живым: без неё он был бы уничтожен сразу
      // после чтения и «перезапросил» бы конфиг в любом случае.
      final subscription = container.listen(configProvider, (_, _) {});
      addTearDown(subscription.close);

      await container.read(languageProvider.notifier).change(AppLanguage.ru);
      await container.read(configProvider.future);

      expect(adapter.requests, hasLength(2));
      expect(adapter.lastRequest.headers['Accept-Language'], 'ru');
    });

    test('недоступный бэкенд даёт ApiException, а не сырой DioException',
        () async {
      final adapter = RecordingAdapter(body: const {}, statusCode: 503);
      final container = await containerWith(adapter);
      // Подписка держит провайдер живым: без неё Riverpod уничтожает его
      // прямо в состоянии загрузки, и до ошибки дело не доходит.
      final subscription = container.listen(configProvider, (_, _) {});
      addTearDown(subscription.close);

      // Ошибка читается из состояния провайдера, а не ловится с future:
      // упавший FutureProvider остаётся в AsyncLoading, пока Riverpod
      // повторяет запрос, и `.future` за это время не завершается.
      while (container.read(configProvider).error == null) {
        await Future<void>.delayed(Duration.zero);
      }

      expect(container.read(configProvider).error, isA<ApiBadStatus>());
      // Ответ сервера не повторяется: `503` от повтора не исправится, а на
      // слабой сети десять дефолтных попыток Riverpod — это сорок секунд
      // запросов впустую.
      expect(adapter.requests, hasLength(1));
    });

    test('конфиг переживает офлайн: зоны читаются из кеша', () async {
      // Цвета и подписи зон таблицы живут только в конфиге (§2.2), поэтому
      // без его кеша офлайн-таблица теряла бы зоны — найдено живым прогоном
      // с остановленным бэкендом на этапе 5.
      final database = CacheDatabase(NativeDatabase.memory());
      addTearDown(database.close);
      final online = await containerWith(
        RecordingAdapter(body: configBody),
        database: database,
      );
      await online.read(configProvider.future);

      // Новый контейнер на той же базе — как перезапуск приложения без сети.
      final offline = await containerWith(
        RecordingAdapter(body: const {}, statusCode: 503),
        database: database,
      );
      final config = await offline.read(configProvider.future);

      expect(config.value.currentRound, 22);
      expect(config.value.timezone, 'Asia/Almaty');
      // Данные из кеша помечены несвежими — на экранах это плашка возраста.
      expect(config.isStale, isTrue);
    });

    test('недоступность сети повторяется, но не бесконечно', () {
      // Сеть — единственный случай, который проходит сам, поэтому повтор
      // имеет смысл; ответ сервера и ошибки разбора — нет.
      expect(retryNetworkFailures(0, const ApiUnavailable()), isNotNull);
      expect(retryNetworkFailures(2, const ApiTimeout()), isNotNull);
      expect(retryNetworkFailures(3, const ApiUnavailable()), isNull);
      expect(retryNetworkFailures(0, const ApiNotFound()), isNull);
      expect(
        retryNetworkFailures(0, const ApiBadStatus(statusCode: 503)),
        isNull,
      );
    });
  });
}
