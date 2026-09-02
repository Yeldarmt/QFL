import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/cache/response_cache.dart';
import 'package:qfl/core/football/positions.dart';
import 'package:qfl/core/money/money.dart';

/// Чем сужен прайс-лист: амплуа, клуб, потолок цены и порядок.
///
/// Все четыре параметра уезжают на бэкенд (`v1FantasyPlayersList`), своей
/// фильтрации у клиента нет и быть не должно: порядок по фамилии задаёт
/// коллация языка запроса (казахский алфавит средствами Dart не
/// воспроизводится — `String.compareTo` сравнивает кодовые точки), а два
/// фильтра над одними данными однажды разошлись бы.
@immutable
class PriceFilter {
  /// Создаёт набор параметров прайс-листа.
  const PriceFilter({
    this.position,
    this.clubId,
    this.maxPrice,
    this.sort = Sort.minusPrice,
  });

  /// Амплуа; `null` — все.
  ///
  /// Задаётся местом на поле, а не выбором пользователя: место в составе
  /// принадлежит линии (§4.1: 2-5-5-3), и замена защитника полузащитником —
  /// это не фильтр, а состав, которого сервер не примет.
  final PositionEnum? position;

  /// Клуб; `null` — все.
  final int? clubId;

  /// Потолок цены; `null` — без потолка.
  final Money? maxPrice;

  /// Порядок: по цене или по фамилии на языке запроса.
  final Sort sort;

  /// Тот же фильтр с другим полем.
  PriceFilter copyWith({
    PositionEnum? position,
    int? clubId,
    Money? maxPrice,
    Sort? sort,
    bool resetClub = false,
    bool resetMaxPrice = false,
  }) => PriceFilter(
    position: position ?? this.position,
    clubId: resetClub ? null : clubId ?? this.clubId,
    maxPrice: resetMaxPrice ? null : maxPrice ?? this.maxPrice,
    sort: sort ?? this.sort,
  );

  /// Ключ кеша и часть ключа семейства провайдеров.
  @override
  String toString() =>
      'pos=${position?.json ?? ''}|club=${clubId ?? ''}'
      '|max=${maxPrice ?? ''}|sort=${sort.json}';

  @override
  bool operator ==(Object other) =>
      other is PriceFilter && other.toString() == toString();

  @override
  int get hashCode => toString().hashCode;
}

/// Прайс-лист серии и сама серия (§6.3): сеть пополняет кеш, экран рисуется из
/// кеша (§3.4).
///
/// Кеш здесь уместен ровно в той мере, в какой он неуместен у состава: цены
/// заморожены серией (`PlayerPrice.series`) и внутри неё не меняются, как и
/// бюджет с признаком Wildcard, — то есть это справочные данные, ради которых
/// §3.4 и написан. Состав же — состояние, которое пользователь сам правит, и
/// он не кешируется никогда (`MyTeamRepository`).
class PriceListRepository {
  /// Создаёт репозиторий.
  ///
  /// [languageCode] входит в ключ кеша: имена игроков и названия клубов
  /// приходят локализованными, а порядок `sort=name` задаётся коллацией языка
  /// запроса — без языка в ключе смена языка без сети показала бы прежние
  /// строки в прежнем порядке.
  PriceListRepository({
    required this._api,
    required this._cache,
    required String languageCode,
    DateTime Function()? now,
  }) : _language = languageCode,
       _now = now ?? DateTime.now;

  final QflApi _api;
  final ResponseCache _cache;
  final String _language;
  final DateTime Function() _now;

  /// Сохранённый прайс-лист по фильтру [filter]; `null` — его не запрашивали.
  Future<Cached<List<PlayerPrice>>?> cachedPrices(PriceFilter filter) =>
      _cache.read(_pricesKey(filter), _decodePrices);

  /// Прайс-лист по фильтру [filter] из сети; ответ попадает в кеш.
  Future<Cached<List<PlayerPrice>>> fetchPrices(PriceFilter filter) async {
    final prices = await callApi(
      () => _api.v1.v1FantasyPlayersList(
        position: filter.position?.asFilter,
        team: filter.clubId,
        // Контракт ждёт число (`max_price`), деньги внутри клиента — целые
        // десятые: перевод здесь, на самой границе, а не в экране.
        maxPrice: filter.maxPrice == null ? null : filter.maxPrice!.tenths / 10,
        sort: filter.sort,
      ),
    );
    return _cache.writeAndWrap(
      _pricesKey(filter),
      prices,
      [for (final price in prices) price.toJson()],
      _now(),
    );
  }

  /// Сохранённая серия; `null` — её не запрашивали.
  Future<Cached<FantasySeries>?> cachedSeries() =>
      _cache.read(_seriesKey, _decodeSeries);

  /// Текущая серия из сети; ответ попадает в кеш.
  ///
  /// Нужна экрану дважды: бюджетом, по которому считается остаток при выборе
  /// игрока, и признаком `wildcardAvailable` — §4.1 даёт Wildcard только серии
  /// длиннее восьми туров, и в короткой его не показывают вовсе.
  Future<Cached<FantasySeries>> fetchSeries() async {
    final series = await callApi(
      () => _api.v1.v1FantasySeriesCurrentRetrieve(),
    );
    return _cache.writeAndWrap(_seriesKey, series, series.toJson(), _now());
  }

  String get _seriesKey => 'fantasy-series|lang=$_language';
  String _pricesKey(PriceFilter filter) =>
      'fantasy-prices|$filter|lang=$_language';

  static List<PlayerPrice> _decodePrices(Object? json) => [
    for (final price in json! as List<Object?>)
      PlayerPrice.fromJson(price! as Map<String, Object?>),
  ];

  static FantasySeries _decodeSeries(Object? json) =>
      FantasySeries.fromJson(json! as Map<String, Object?>);
}
