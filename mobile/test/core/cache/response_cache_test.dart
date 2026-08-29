import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/response_cache.dart';

void main() {
  late CacheDatabase database;
  late ResponseCache cache;

  setUp(() {
    database = CacheDatabase(NativeDatabase.memory());
    cache = ResponseCache(database);
    addTearDown(database.close);
  });

  group('кеш ответов', () {
    test('возвращает сохранённое вместе со временем ответа', () async {
      final fetchedAt = DateTime.utc(2026, 8, 29, 9, 35);

      await cache.write('rounds|lang=kk', [
        {'round': 3},
      ], fetchedAt);
      final stored = await cache.read('rounds|lang=kk', _decodeRounds);

      expect(stored, isNotNull);
      expect(stored!.value, [3]);
      expect(stored.fetchedAt.toUtc(), fetchedAt);
      // Кеш всегда несвежий: свежесть появляется только с ответом сети.
      expect(stored.isStale, isTrue);
    });

    test('о незнакомом ключе сообщает null, а не пустым значением', () async {
      expect(await cache.read('rounds|lang=ru', _decodeRounds), isNull);
    });

    test('ключи разных языков не пересекаются', () async {
      // Названия клубов локализует бэкенд: без языка в ключе после
      // переключения на русский экран показал бы казахские названия.
      final now = DateTime.utc(2026, 8, 29);

      await cache.write('rounds|lang=kk', [
        {'round': 1},
      ], now);
      await cache.write('rounds|lang=ru', [
        {'round': 2},
      ], now);

      expect((await cache.read('rounds|lang=kk', _decodeRounds))!.value, [1]);
      expect((await cache.read('rounds|lang=ru', _decodeRounds))!.value, [2]);
    });

    test('тело, которое не разобралось, выбрасывается вместо падения',
        () async {
      // В кеше мог остаться ответ прошлой версии приложения, собранной по
      // другой схеме: падение на нём означало бы навсегда сломанный экран.
      final now = DateTime.utc(2026, 8, 29);
      await cache.write('rounds|lang=kk', {'unexpected': 'shape'}, now);

      expect(await cache.read('rounds|lang=kk', _decodeRounds), isNull);
      // Испорченная запись именно удалена, а не просто пропущена: иначе она
      // мешала бы при каждом открытии экрана.
      expect(await database.readResponse('rounds|lang=kk'), isNull);
    });
  });
}

List<int> _decodeRounds(Object? json) => [
      for (final item in json! as List<Object?>)
        (item! as Map<String, Object?>)['round']! as int,
    ];
