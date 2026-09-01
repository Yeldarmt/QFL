import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/cache/cache_first_load.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/price_list_repository.dart';

/// Репозиторий прайс-листа и серии.
final priceListRepositoryProvider = Provider<PriceListRepository>(
  (ref) => PriceListRepository(
    api: ref.watch(apiProvider),
    cache: ref.watch(responseCacheProvider),
    languageCode: ref.watch(languageProvider).code,
  ),
);

/// Текущая серия: бюджет и признак доступности Wildcard (§4.1).
final fantasySeriesProvider =
    AsyncNotifierProvider<FantasySeriesController, Cached<FantasySeries>>(
      FantasySeriesController.new,
      retry: noAutomaticRetry,
    );

/// Загрузка текущей серии.
class FantasySeriesController extends AsyncNotifier<Cached<FantasySeries>>
    with CacheFirstLoad<FantasySeries> {
  late PriceListRepository _repository;

  @override
  Future<Cached<FantasySeries>> build() {
    _repository = ref.watch(priceListRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<FantasySeries>?> readCache() => _repository.cachedSeries();

  @override
  Future<Cached<FantasySeries>> fetch() => _repository.fetchSeries();
}

/// Бюджет серии; `null` — серия ещё не загружена.
///
/// Отдельно от самой серии, потому что спрашивают именно его: и остаток при
/// выборе игрока, и отказ по деньгам считаются от бюджета, а не от карточки
/// серии целиком.
final seriesBudgetProvider = Provider<Money?>((ref) {
  final series = ref.watch(fantasySeriesProvider).value;
  return series == null ? null : Money.parse(series.value.budget);
});

/// Прайс-лист серии по фильтру [PriceFilter] (§6.3).
///
/// Семейство по фильтру, а не один список с отбором на клиенте: и фильтры, и
/// порядок задаёт бэкенд (`PriceFilter`), поэтому каждый набор параметров —
/// свой запрос и свой ключ кеша.
// Тип семейства (`AsyncNotifierProviderFamily`) из `flutter_riverpod` не
// экспортируется, поэтому написать его слева нельзя — параметры заданы справа.
// ignore: specify_nonobvious_property_types
final pricesProvider =
    AsyncNotifierProvider.family<
      PricesController,
      Cached<List<PlayerPrice>>,
      PriceFilter
    >(PricesController.new, retry: noAutomaticRetry);

/// Загрузка прайс-листа по одному фильтру.
class PricesController extends AsyncNotifier<Cached<List<PlayerPrice>>>
    with CacheFirstLoad<List<PlayerPrice>> {
  /// Создаёт загрузку прайс-листа по фильтру [filter].
  PricesController(this.filter);

  /// Фильтр, который грузит этот экземпляр.
  final PriceFilter filter;

  late PriceListRepository _repository;

  @override
  Future<Cached<List<PlayerPrice>>> build() {
    _repository = ref.watch(priceListRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<List<PlayerPrice>>?> readCache() =>
      _repository.cachedPrices(filter);

  @override
  Future<Cached<List<PlayerPrice>>> fetch() => _repository.fetchPrices(filter);
}

/// Весь прайс-лист серии — тот, из которого состав узнаёт свои цены.
const wholePriceList = PriceFilter();

/// Цены и клубы всех игроков серии.
///
/// Второй запрос рядом с витриной выбора, и роль у него другая: витрина —
/// это отфильтрованный бэкендом список, который человек листает, а каталог —
/// справочник, по которому считаются деньги собранного состава и лимит «три из
/// клуба». Отфильтрованный список для этого не годится: в нём нет тех, кто уже
/// в составе, а именно их цены и складываются.
///
/// Пустой каталог — не ошибка, а «ещё не загрузили»: экран в этом случае
/// показывает бюджет, посчитанный сервером, и не считает свой.
final priceCatalogProvider = Provider<PriceCatalog>((ref) {
  final prices = ref.watch(pricesProvider(wholePriceList)).value;
  return prices == null ? PriceCatalog.empty : PriceCatalog.of(prices.value);
});
