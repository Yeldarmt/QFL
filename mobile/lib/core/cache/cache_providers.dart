import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/response_cache.dart';

/// База офлайн-кеша. Одна на приложение: соединение открывается лениво и
/// закрывается вместе с контейнером провайдеров.
final cacheDatabaseProvider = Provider<CacheDatabase>((ref) {
  final database = CacheDatabase();
  ref.onDispose(database.close);
  return database;
});

/// Кеш ответов API поверх базы.
final responseCacheProvider = Provider<ResponseCache>(
  (ref) => ResponseCache(ref.watch(cacheDatabaseProvider)),
);
