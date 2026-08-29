import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/cache/response_cache.dart';

/// Справочник клубов и игроков (§2.3): сеть пополняет кеш, экран рисуется из
/// кеша (§3.4).
///
/// Один репозиторий на клуб, состав и игрока, а не три: все четыре ответа
/// приходят из одного приложения бэкенда, кешируются одинаково и различаются
/// только ключом. Разъехавшиеся копии означали бы, что клуб в офлайне
/// открывается, а его состав — нет.
class CatalogRepository {
  /// Создаёт репозиторий.
  ///
  /// [languageCode] входит в каждый ключ кеша: названия клубов, имена игроков
  /// и названия стран бэкенд отдаёт локализованными по `Accept-Language`, и
  /// без языка в ключе смена языка без сети показала бы прежние строки.
  CatalogRepository({
    required this._api,
    required this._cache,
    required String languageCode,
    DateTime Function()? now,
  })  : _language = languageCode,
        _now = now ?? DateTime.now;

  final QflApi _api;
  final ResponseCache _cache;
  final String _language;
  final DateTime Function() _now;

  /// Сохранённый список клубов или `null`, если его ещё не запрашивали.
  Future<Cached<List<Team>>?> cachedTeams() =>
      _cache.read(_teamsKey, _decodeTeams);

  /// Список клубов из сети; ответ попадает в кеш.
  ///
  /// Порядок задаёт бэкенд коллацией языка запроса (`catalog/0003`), клиент
  /// список не пересортировывает: казахский алфавит (К перед Қ) средствами
  /// Dart не воспроизводится — `String.compareTo` сравнивает кодовые точки.
  Future<Cached<List<Team>>> fetchTeams() async {
    final teams = await callApi(() => _api.v1.v1TeamsList());
    return _store(_teamsKey, teams, (team) => team.toJson());
  }

  /// Сохранённый клуб или `null`.
  Future<Cached<Team>?> cachedTeam(int teamId) =>
      _cache.read(_teamKey(teamId), _decodeTeam);

  /// Клуб из сети; ответ попадает в кеш.
  Future<Cached<Team>> fetchTeam(int teamId) async {
    final team = await callApi(() => _api.v1.v1TeamsRetrieve(id: teamId));
    return _storeOne(_teamKey(teamId), team, team.toJson());
  }

  /// Сохранённый состав клуба или `null`.
  Future<Cached<List<Player>>?> cachedSquad(int teamId) =>
      _cache.read(_squadKey(teamId), _decodePlayers);

  /// Состав клуба из сети; ответ попадает в кеш.
  Future<Cached<List<Player>>> fetchSquad(int teamId) async {
    final squad = await callApi(() => _api.v1.v1TeamsSquadList(id: teamId));
    return _store(_squadKey(teamId), squad, (player) => player.toJson());
  }

  /// Сохранённая карточка игрока или `null`.
  Future<Cached<PlayerWithSeasonStats>?> cachedPlayer(int playerId) =>
      _cache.read(_playerKey(playerId), _decodePlayer);

  /// Карточка игрока из сети; ответ попадает в кеш.
  Future<Cached<PlayerWithSeasonStats>> fetchPlayer(int playerId) async {
    final player = await callApi(() => _api.v1.v1PlayersRetrieve(id: playerId));
    return _storeOne(_playerKey(playerId), player, player.toJson());
  }

  Future<Cached<List<T>>> _store<T>(
    String key,
    List<T> items,
    Map<String, Object?> Function(T) encode,
  ) async {
    final fetchedAt = _now();
    await _cache.write(key, items.map(encode).toList(), fetchedAt);
    return Cached(value: items, fetchedAt: fetchedAt, isStale: false);
  }

  Future<Cached<T>> _storeOne<T>(
    String key,
    T item,
    Map<String, Object?> json,
  ) async {
    final fetchedAt = _now();
    await _cache.write(key, json, fetchedAt);
    return Cached(value: item, fetchedAt: fetchedAt, isStale: false);
  }

  String get _teamsKey => 'teams|lang=$_language';
  String _teamKey(int teamId) => 'team=$teamId|lang=$_language';
  String _squadKey(int teamId) => 'squad=$teamId|lang=$_language';
  String _playerKey(int playerId) => 'player=$playerId|lang=$_language';

  static List<Team> _decodeTeams(Object? json) => [
        for (final team in json! as List<Object?>)
          Team.fromJson(team! as Map<String, Object?>),
      ];

  static Team _decodeTeam(Object? json) =>
      Team.fromJson(json! as Map<String, Object?>);

  static List<Player> _decodePlayers(Object? json) => [
        for (final player in json! as List<Object?>)
          Player.fromJson(player! as Map<String, Object?>),
      ];

  static PlayerWithSeasonStats _decodePlayer(Object? json) =>
      PlayerWithSeasonStats.fromJson(json! as Map<String, Object?>);
}
