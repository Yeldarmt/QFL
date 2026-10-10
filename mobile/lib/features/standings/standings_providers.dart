import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/cache/cache_first_load.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/features/standings/data/standings_repository.dart';

/// Репозиторий турнирной таблицы.
final standingsRepositoryProvider = Provider<StandingsRepository>(
  (ref) => StandingsRepository(
    api: ref.watch(apiProvider),
    cache: ref.watch(responseCacheProvider),
    languageCode: ref.watch(languageProvider).code,
  ),
);

/// Турнирная таблица (§2.2).
final standingsProvider =
    AsyncNotifierProvider<StandingsController, Cached<List<Standing>>>(
  StandingsController.new,
  retry: noAutomaticRetry,
);

/// Загрузка турнирной таблицы.
class StandingsController extends AsyncNotifier<Cached<List<Standing>>>
    with CacheFirstLoad<List<Standing>> {
  late StandingsRepository _repository;

  @override
  Future<Cached<List<Standing>>> build() {
    _repository = ref.watch(standingsRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<List<Standing>>?> readCache() => _repository.cachedStandings();

  @override
  Future<Cached<List<Standing>>> fetch() => _repository.fetchStandings();
}

/// Цветовые зоны таблицы, настроенные на бэкенде.
///
/// Пока конфиг не доехал, зон нет — таблица рисуется без цвета, а не ждёт
/// ответа: старт ждёт конфиг не дольше двух секунд (`StartupGate`), дальше
/// экраны живут без него (решение от 2026-08-29, потолок — этап 6c
/// QFL-closed-test).
final standingZonesProvider = Provider<List<StandingZone>>(
  (ref) => ref.watch(configProvider).value?.value.standingZones ?? const [],
);
