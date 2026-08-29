import 'dart:convert';

import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/cached.dart';

/// Кеш ответов API: положить, достать, выбросить испорченное.
class ResponseCache {
  /// Создаёт кеш поверх базы.
  const ResponseCache(this._database);

  final CacheDatabase _database;

  /// Достаёт ответ и разбирает его функцией [decode].
  ///
  /// Тело, которое не разобралось, удаляется, а вызывающий получает `null`.
  /// В кеше мог остаться ответ предыдущей версии приложения, собранной по
  /// другой схеме: падение на нём означало бы навсегда сломанный экран —
  /// до переустановки приложения.
  Future<Cached<T>?> read<T>(
    String key,
    T Function(Object? json) decode,
  ) async {
    final row = await _database.readResponse(key);
    if (row == null) return null;

    try {
      return Cached(
        value: decode(jsonDecode(row.body)),
        fetchedAt: row.fetchedAt,
        // Кеш всегда отдаётся как несвежий: свежесть появляется только
        // вместе с удачным ответом сети.
        isStale: true,
      );
    } on Object {
      await _database.deleteResponse(key);
      return null;
    }
  }

  /// Сохраняет тело ответа под ключом [key].
  Future<void> write(String key, Object? json, DateTime fetchedAt) =>
      _database.writeResponse(
        CachedResponse(
          key: key,
          body: jsonEncode(json),
          fetchedAt: fetchedAt,
        ),
      );
}
