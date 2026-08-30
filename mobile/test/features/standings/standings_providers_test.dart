import 'package:drift/native.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/qfl_api.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:qfl/features/standings/data/standing_zones.dart';
import 'package:qfl/features/standings/standings_providers.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

const _configPath = '/api/v1/config/';

void main() {
  test('неудачное обновление помечает показанные данные несвежими', () async {
    // §3.4: экран, открытый до потери сети, не должен молча показывать
    // устаревающие данные как свежие — плашка возраста включается по факту
    // неудачного обновления (находка devtools-verify на этапе 5).
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final backend = FakeBackend({
      '/api/v1/standings/': [
        fixtures.standing(position: 1, teamId: 1, teamName: 'Ордабасы'),
      ],
    });
    final database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);

    final container = ProviderContainer(
      overrides: [
        settingsStoreProvider.overrideWithValue(SettingsStore(prefs)),
        cacheDatabaseProvider.overrideWithValue(database),
        apiProvider.overrideWith(
          (ref) => QflApi(createDio()..httpClientAdapter = backend),
        ),
      ],
    );
    addTearDown(container.dispose);

    final fresh = await container.read(standingsProvider.future);
    expect(fresh.isStale, isFalse);

    backend.offline = true;
    await container.read(standingsProvider.notifier).refresh();

    final shown = container.read(standingsProvider).value!;
    expect(shown.value, hasLength(1), reason: 'данные остаются на экране');
    expect(shown.isStale, isTrue);
    expect(shown.fetchedAt, fresh.fetchedAt, reason: 'возраст тот же');
  });

  test('границы зон применяются без переустановки приложения', () async {
    // §2.2: зоны настраиваются на бэкенде. Проверяется буквально это —
    // администратор расширил зону вылета, и клиент показывает новую границу,
    // перечитав конфиг, а не обновившись в сторе.
    SharedPreferences.setMockInitialValues({});
    final prefs = await SharedPreferences.getInstance();
    final backend = FakeBackend({
      _configPath: fixtures.config(
        zones: [
          fixtures.standingZone(
            code: 'relegation',
            name: 'Зона вылета',
            color: '#B23A3A',
            from: 16,
            to: 16,
          ),
        ],
      ),
    });
    final database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);

    final container = ProviderContainer(
      overrides: [
        settingsStoreProvider.overrideWithValue(SettingsStore(prefs)),
        cacheDatabaseProvider.overrideWithValue(database),
        apiProvider.overrideWith(
          (ref) => QflApi(createDio()..httpClientAdapter = backend),
        ),
      ],
    );
    addTearDown(container.dispose);

    await container.read(configProvider.future);
    expect(
      zoneForPosition(container.read(standingZonesProvider), 15),
      isNull,
    );

    backend.responses[_configPath] = fixtures.config(
      zones: [
        fixtures.standingZone(
          code: 'relegation',
          name: 'Зона вылета',
          color: '#B23A3A',
          from: 15,
          to: 16,
        ),
      ],
    );
    // Подписка держит провайдер живым, пока сеть догоняет: конфиг с этапа 5
    // отдаёт сначала кеш (со старыми границами), а новые границы приезжают
    // следующим значением.
    final subscription = container.listen(configProvider, (_, _) {});
    addTearDown(subscription.close);
    await container.refresh(configProvider.future);

    final deadline = DateTime.now().add(const Duration(seconds: 5));
    while (zoneForPosition(container.read(standingZonesProvider), 15) == null) {
      expect(DateTime.now().isBefore(deadline), isTrue,
          reason: 'новые границы зон так и не доехали');
      await Future<void>.delayed(Duration.zero);
    }

    expect(
      zoneForPosition(container.read(standingZonesProvider), 15)?.code,
      'relegation',
    );
  });
}
