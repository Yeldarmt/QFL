import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/cache/cache_first_load.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/features/catalog/data/catalog_repository.dart';

/// Репозиторий справочника клубов и игроков.
final catalogRepositoryProvider = Provider<CatalogRepository>(
  (ref) => CatalogRepository(
    api: ref.watch(apiProvider),
    cache: ref.watch(responseCacheProvider),
    languageCode: ref.watch(languageProvider).code,
  ),
);

/// Список клубов, отсортированный бэкендом по языку интерфейса (§2.3).
final teamsProvider =
    AsyncNotifierProvider<TeamsController, Cached<List<Team>>>(
  TeamsController.new,
  retry: noAutomaticRetry,
);

/// Загрузка списка клубов.
class TeamsController extends AsyncNotifier<Cached<List<Team>>>
    with CacheFirstLoad<List<Team>> {
  late CatalogRepository _repository;

  @override
  Future<Cached<List<Team>>> build() {
    _repository = ref.watch(catalogRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<List<Team>>?> readCache() => _repository.cachedTeams();

  @override
  Future<Cached<List<Team>>> fetch() => _repository.fetchTeams();
}

/// Карточка клуба (§2.3).
// Тип семейства (`AsyncNotifierProviderFamily`) из `flutter_riverpod` не
// экспортируется, поэтому написать его слева нельзя — параметры заданы справа.
// ignore: specify_nonobvious_property_types
final teamProvider =
    AsyncNotifierProvider.family<TeamController, Cached<Team>, int>(
  TeamController.new,
  retry: noAutomaticRetry,
);

/// Загрузка карточки клуба.
class TeamController extends AsyncNotifier<Cached<Team>>
    with CacheFirstLoad<Team> {
  /// Создаёт загрузку клуба [teamId].
  TeamController(this.teamId);

  /// Клуб, который грузит этот экземпляр.
  final int teamId;

  late CatalogRepository _repository;

  @override
  Future<Cached<Team>> build() {
    _repository = ref.watch(catalogRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<Team>?> readCache() => _repository.cachedTeam(teamId);

  @override
  Future<Cached<Team>> fetch() => _repository.fetchTeam(teamId);
}

/// Состав клуба (§2.3).
// ignore: specify_nonobvious_property_types
final squadProvider =
    AsyncNotifierProvider.family<SquadController, Cached<List<Player>>, int>(
  SquadController.new,
  retry: noAutomaticRetry,
);

/// Загрузка состава клуба.
class SquadController extends AsyncNotifier<Cached<List<Player>>>
    with CacheFirstLoad<List<Player>> {
  /// Создаёт загрузку состава клуба [teamId].
  SquadController(this.teamId);

  /// Клуб, чей состав грузит этот экземпляр.
  final int teamId;

  late CatalogRepository _repository;

  @override
  Future<Cached<List<Player>>> build() {
    _repository = ref.watch(catalogRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<List<Player>>?> readCache() => _repository.cachedSquad(teamId);

  @override
  Future<Cached<List<Player>>> fetch() => _repository.fetchSquad(teamId);
}

/// Карточка игрока со статистикой сезона (§2.3).
// ignore: specify_nonobvious_property_types
final playerProvider = AsyncNotifierProvider.family<PlayerController,
    Cached<PlayerWithSeasonStats>, int>(
  PlayerController.new,
  retry: noAutomaticRetry,
);

/// Загрузка карточки игрока.
class PlayerController extends AsyncNotifier<Cached<PlayerWithSeasonStats>>
    with CacheFirstLoad<PlayerWithSeasonStats> {
  /// Создаёт загрузку карточки игрока [playerId].
  PlayerController(this.playerId);

  /// Игрок, чью карточку грузит этот экземпляр.
  final int playerId;

  late CatalogRepository _repository;

  @override
  Future<Cached<PlayerWithSeasonStats>> build() {
    _repository = ref.watch(catalogRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<PlayerWithSeasonStats>?> readCache() =>
      _repository.cachedPlayer(playerId);

  @override
  Future<Cached<PlayerWithSeasonStats>> fetch() =>
      _repository.fetchPlayer(playerId);
}

/// Показывать ли логотипы клубов.
///
/// Флаг — рубильник перед публикацией в сторах (§5.2): бэкенд при выключенном
/// флаге не отдаёт ссылку вовсе, но клиент не должен зависеть от того, что
/// сервер уже обновлён. Конфиг не доехал — логотипов нет, монограмма
/// показывается сразу, а не после ответа (старт экранами конфига не гейтится).
final clubLogosEnabledProvider = Provider<bool>(
  (ref) => ref.watch(configProvider).value?.value.clubLogosEnabled ?? false,
);
