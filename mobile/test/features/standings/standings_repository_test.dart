import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/qfl_api.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/response_cache.dart';
import 'package:qfl/features/standings/data/standings_repository.dart';

import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

const _standingsPath = '/api/v1/standings/';

void main() {
  late FakeBackend backend;
  late CacheDatabase database;

  StandingsRepository repositoryFor(String language) => StandingsRepository(
        api: QflApi(createDio()..httpClientAdapter = backend),
        cache: ResponseCache(database),
        languageCode: language,
        now: () => DateTime.utc(2026, 8, 29, 9, 35),
      );

  setUp(() {
    backend = FakeBackend({
      _standingsPath: [
        fixtures.standing(position: 1, teamId: 1, teamName: 'Ордабасы'),
        fixtures.standing(position: 2, teamId: 4, teamName: 'Қайрат'),
      ],
    });
    database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);
  });

  group('репозиторий таблицы', () {
    test('ответ сети читается из кеша без сети', () async {
      final repository = repositoryFor('kk');

      final fresh = await repository.fetchStandings();
      expect(fresh.isStale, isFalse);
      expect(fresh.value, hasLength(2));

      backend.offline = true;
      final cached = await repository.cachedStandings();

      expect(cached!.value.map((row) => row.position), [1, 2]);
      expect(cached.value.first.team.name, 'Ордабасы');
      expect(cached.fetchedAt.toUtc(), DateTime.utc(2026, 8, 29, 9, 35));
      expect(cached.isStale, isTrue);
    });

    test('кеш разных языков не пересекается', () async {
      // Бэкенд локализует и названия клубов, и подписи зон.
      await repositoryFor('kk').fetchStandings();

      expect(await repositoryFor('ru').cachedStandings(), isNull);
      expect(await repositoryFor('kk').cachedStandings(), isNotNull);
    });

    test('без кеша и без сети поднимается ApiException', () async {
      backend.offline = true;

      await expectLater(
        repositoryFor('kk').fetchStandings(),
        throwsA(isA<ApiUnavailable>()),
      );
    });
  });
}
