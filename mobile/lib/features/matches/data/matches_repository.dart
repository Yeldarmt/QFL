import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/cache/response_cache.dart';

/// Матчи и туры: сеть пополняет кеш, экран рисуется из кеша (§3.4).
///
/// Репозиторий не решает, что показать: он умеет достать сохранённое
/// ([cachedRounds], [cachedRoundMatches], [cachedMatch]) и сходить в сеть
/// ([fetchRounds], [fetchRoundMatches], [fetchMatch]). Порядок «сначала кеш,
/// потом сеть» задают провайдеры экрана — так его видно одним куском, а не
/// размазанным по слоям.
class MatchesRepository {
  /// Создаёт репозиторий.
  ///
  /// [languageCode] входит в ключи кеша: названия клубов локализует бэкенд по
  /// `Accept-Language`, и без языка в ключе после переключения на русский
  /// экран показывал бы казахские названия из кеша.
  MatchesRepository({
    required this._api,
    required this._cache,
    required String languageCode,
    DateTime Function()? now,
  })  : _language = languageCode,
        _now = now ?? DateTime.now;

  /// Сколько страниц готовы прочитать за один заход.
  ///
  /// Тур короче страницы (`page_size = 20` в `config/pagination.py`, в туре
  /// восемь матчей), поэтому в норме цикл делает один запрос. Ограничение
  /// нужно на случай бэкенда, который отдаёт курсор бесконечно: экран должен
  /// показать что-то, а не листать вечно.
  static const _maxPages = 10;

  final QflApi _api;
  final ResponseCache _cache;
  final String _language;
  final DateTime Function() _now;

  /// Сохранённый список туров или `null`, если его ещё не запрашивали.
  Future<Cached<List<Round>>?> cachedRounds() =>
      _cache.read(_roundsKey, _decodeRounds);

  /// Список туров из сети; ответ попадает в кеш.
  ///
  /// Сезон не передаётся: бэкенд подставляет текущий сам
  /// (`apps/matches/services.current_season`), и клиенту незачем знать о нём
  /// раньше, чем понадобится архив прошлых сезонов (в первом релизе его нет).
  Future<Cached<List<Round>>> fetchRounds() async {
    final rounds = await callApi(() => _api.v1.v1MatchesRoundsList());
    return _store(
      _roundsKey,
      rounds,
      rounds.map((round) => round.toJson()).toList(),
    );
  }

  /// Сохранённые матчи тура или `null`, если тур ещё не открывали.
  Future<Cached<List<MatchList>>?> cachedRoundMatches(int round) =>
      _cache.read(_matchesKey(round), _decodeMatches);

  /// Матчи тура из сети; ответ попадает в кеш.
  Future<Cached<List<MatchList>>> fetchRoundMatches(int round) async {
    final matches = <MatchList>[];
    String? cursor;

    for (var page = 0; page < _maxPages; page++) {
      final response = await callApi(
        () => _api.v1.v1MatchesList(round: round, cursor: cursor),
      );
      matches.addAll(response.results);
      cursor = _cursorOf(response.next);
      if (cursor == null) break;
    }

    return _store(
      _matchesKey(round),
      matches,
      matches.map((match) => match.toJson()).toList(),
    );
  }

  /// Сохранённая деталь матча или `null`, если матч ещё не открывали.
  Future<Cached<MatchDetail>?> cachedMatch(int matchId) =>
      _cache.read(_matchKey(matchId), _decodeMatchDetail);

  /// Деталь матча из сети; ответ попадает в кеш.
  ///
  /// Кешируется вместе с событиями и составами: §3.4 требует, чтобы открытый
  /// однажды матч открывался и без сети, а таймлайн без имён — это экран с
  /// идентификаторами вместо игроков.
  Future<Cached<MatchDetail>> fetchMatch(int matchId) async {
    final match = await callApi(() => _api.v1.v1MatchesRetrieve(id: matchId));
    return _store(_matchKey(matchId), match, match.toJson());
  }

  /// Идущие матчи (§2.1).
  ///
  /// В кеш не попадают намеренно: к следующему опросу счёт устаревает, а
  /// показанный офлайн «живой» матч вводил бы в заблуждение — идёт он или
  /// закончился час назад, из такого ответа не видно.
  Future<List<MatchList>> liveMatches() =>
      callApi(() => _api.v1.v1MatchesLiveList());

  String get _roundsKey => 'rounds|lang=$_language';

  String _matchesKey(int round) => 'matches?round=$round|lang=$_language';

  String _matchKey(int matchId) => 'match=$matchId|lang=$_language';

  Future<Cached<T>> _store<T>(String key, T value, Object? json) async {
    final fetchedAt = _now();
    await _cache.write(key, json, fetchedAt);
    return Cached(value: value, fetchedAt: fetchedAt, isStale: false);
  }

  static List<Round> _decodeRounds(Object? json) =>
      (json! as List<Object?>).map(_decodeRound).toList();

  static Round _decodeRound(Object? json) =>
      Round.fromJson(json! as Map<String, Object?>);

  static List<MatchList> _decodeMatches(Object? json) =>
      (json! as List<Object?>).map(_decodeMatch).toList();

  static MatchList _decodeMatch(Object? json) =>
      MatchList.fromJson(json! as Map<String, Object?>);

  static MatchDetail _decodeMatchDetail(Object? json) =>
      MatchDetail.fromJson(json! as Map<String, Object?>);

  /// Курсор следующей страницы из ссылки `next`.
  ///
  /// Берётся именно параметр, а не сама ссылка: бэкенд собирает её от своего
  /// адреса, а приложение ходит к нему по другому — Android-эмулятор
  /// обращается к `10.0.2.2` (решение от 2026-08-28). Переход по ссылке
  /// целиком увёл бы запрос на хост, которого у устройства нет.
  static String? _cursorOf(String? next) =>
      next == null ? null : Uri.parse(next).queryParameters['cursor'];
}
