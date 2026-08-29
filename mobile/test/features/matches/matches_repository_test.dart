import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/qfl_api.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/response_cache.dart';
import 'package:qfl/features/matches/data/matches_repository.dart';

import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

const _roundsPath = '/api/v1/matches/rounds/';
const _matchesPath = '/api/v1/matches/';
const _livePath = '/api/v1/matches/live/';

void main() {
  late FakeBackend backend;
  late CacheDatabase database;
  late ResponseCache cache;

  MatchesRepository repositoryFor(String language) => MatchesRepository(
        api: QflApi(createDio()..httpClientAdapter = backend),
        cache: cache,
        languageCode: language,
        now: () => DateTime.utc(2026, 8, 29, 9, 35),
      );

  setUp(() {
    backend = FakeBackend({
      _roundsPath: [fixtures.round(1), fixtures.round(2, isCurrent: true)],
      _matchesPath: fixtures.matchesPage([fixtures.match(id: 1, round: 2)]),
      _livePath: <Map<String, Object?>>[],
    });
    database = CacheDatabase(NativeDatabase.memory());
    cache = ResponseCache(database);
    addTearDown(database.close);
  });

  group('репозиторий матчей', () {
    test('ответ сети попадает в кеш и читается из него без сети', () async {
      final repository = repositoryFor('kk');

      final fresh = await repository.fetchRounds();
      expect(fresh.isStale, isFalse);
      expect(fresh.value.map((round) => round.round), [1, 2]);

      backend.offline = true;
      final cached = await repository.cachedRounds();

      expect(cached, isNotNull);
      expect(cached!.value.map((round) => round.round), [1, 2]);
      // Возраст данных известен — из него собирается плашка «данные от HH:MM».
      expect(cached.fetchedAt.toUtc(), DateTime.utc(2026, 8, 29, 9, 35));
      expect(cached.isStale, isTrue);
    });

    test('без кеша и без сети поднимается ApiException, а не пустой список',
        () async {
      final repository = repositoryFor('kk');
      backend.offline = true;

      expect(await repository.cachedRounds(), isNull);
      await expectLater(
        repository.fetchRounds(),
        throwsA(isA<ApiUnavailable>()),
      );
    });

    test('кеш разных языков не пересекается', () async {
      // Названия клубов локализует бэкенд: русский экран не должен показывать
      // казахские названия из кеша.
      await repositoryFor('kk').fetchRounds();

      expect(await repositoryFor('ru').cachedRounds(), isNull);
      expect(await repositoryFor('kk').cachedRounds(), isNotNull);
    });

    test('матчи тура запрашиваются по номеру тура', () async {
      await repositoryFor('kk').fetchRoundMatches(2);

      final request = backend.requests.last;
      expect(request.path, _matchesPath);
      expect(request.queryParameters['round'], 2);
    });

    test('страницы склеиваются по курсору из next', () async {
      // На экране по туру второй страницы не бывает (page_size = 20, в туре
      // восемь матчей), но контракт её допускает: незамеченная вторая
      // страница — это молча пропавшие матчи.
      backend.sequences[_matchesPath] = [
        fixtures.matchesPage(
          [fixtures.match(id: 1, round: 2)],
          next: 'http://backend.invalid/api/v1/matches/?round=2&cursor=cD0y',
        ),
        fixtures.matchesPage([fixtures.match(id: 2, round: 2)]),
      ];

      final matches = await repositoryFor('kk').fetchRoundMatches(2);

      expect(matches.value.map((match) => match.id), [1, 2]);
      expect(backend.requestsTo(_matchesPath), 2);
      // Из ссылки берётся только курсор: её хост — адрес бэкенда, а
      // приложение ходит к нему по своему (Android-эмулятор — 10.0.2.2).
      expect(backend.requests.last.queryParameters['cursor'], 'cD0y');
      expect(backend.requests.last.uri.host, isNot('backend.invalid'));
    });

    test('живой счёт в кеш не попадает', () async {
      // К следующему опросу он устареет, а показанный офлайн «идущий» матч
      // ввёл бы в заблуждение.
      await repositoryFor('kk').liveMatches();

      expect(await database.select(database.cachedResponses).get(), isEmpty);
    });
  });
}
