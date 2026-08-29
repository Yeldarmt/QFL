import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/cache/response_cache.dart';

/// Турнирная таблица: сеть пополняет кеш, экран рисуется из кеша (§3.4).
///
/// Устроен так же, как репозиторий матчей: достать сохранённое и сходить в
/// сеть — две отдельные операции, а порядок «сначала кеш» задаёт провайдер.
class StandingsRepository {
  /// Создаёт репозиторий.
  ///
  /// [languageCode] входит в ключ кеша: названия клубов и подписи зон бэкенд
  /// отдаёт локализованными по `Accept-Language`.
  StandingsRepository({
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

  /// Сохранённая таблица или `null`, если её ещё не запрашивали.
  Future<Cached<List<Standing>>?> cachedStandings() =>
      _cache.read(_key, _decode);

  /// Таблица из сети; ответ попадает в кеш.
  ///
  /// Сезон не передаётся: бэкенд подставляет текущий сам, а архив прошлых
  /// сезонов в первый релиз не входит (§2.5).
  Future<Cached<List<Standing>>> fetchStandings() async {
    final rows = await callApi(() => _api.v1.v1StandingsList());
    final fetchedAt = _now();
    await _cache.write(
      _key,
      rows.map((row) => row.toJson()).toList(),
      fetchedAt,
    );
    return Cached(value: rows, fetchedAt: fetchedAt, isStale: false);
  }

  String get _key => 'standings|lang=$_language';

  static List<Standing> _decode(Object? json) => [
        for (final row in json! as List<Object?>)
          Standing.fromJson(row! as Map<String, Object?>),
      ];
}
