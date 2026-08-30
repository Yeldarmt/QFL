@Tags(['live'])
library;

import 'package:drift/native.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/cache/response_cache.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/features/matches/data/matches_repository.dart';

/// Проверка сгенерированного клиента против живого бэкенда.
///
/// Пропускается по умолчанию (`dart_test.yaml`): нужен поднятый `make up`.
/// Запуск: `flutter test --run-skipped -t live`.
///
/// Юнит-тесты на фикстурах ловят разъезд моделей со схемой, но не ловят разъезд
/// схемы с тем, что бэкенд отдаёт по сети, — на этапе 1 именно живая проверка
/// нашла затёртый заголовок `Vary`, которого не увидел ни один тест.
void main() {
  test(
    '/api/v1/config/ отвечает и разбирается в типизированную модель',
    () async {
      final api = createApiClient(currentLanguage: () => AppLanguage.kk);

      final config = await callApi(() => api.v1.v1ConfigRetrieve());

      expect(config.languages, contains('kk'));
      expect(config.defaultLanguage, 'kk');
      expect(config.timezone, 'Asia/Almaty');
    },
  );

  test('Accept-Language действительно меняет язык названий', () async {
    // Заголовок проставляется интерцептором, но проверить, что бэкенд его
    // слушает, можно только на живом ответе.
    final kk = await callApi(
      () =>
          createApiClient(currentLanguage: () => AppLanguage.kk).v1
              .v1ConfigRetrieve(),
    );
    final en = await callApi(
      () =>
          createApiClient(currentLanguage: () => AppLanguage.en).v1
              .v1ConfigRetrieve(),
    );

    expect(kk.tournament?.name, kk.tournament?.nameKk);
    expect(en.tournament?.name, en.tournament?.nameEn);
    expect(kk.tournament?.name, isNot(en.tournament?.name));
  });

  test('список матчей дочитывается до конца без исключения', () async {
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    var page = await callApi(() => api.v1.v1MatchesList());
    var pages = 1;
    while (page.next != null && pages < 50) {
      final cursor = Uri.parse(page.next!).queryParameters['cursor'];
      page = await callApi(() => api.v1.v1MatchesList(cursor: cursor));
      pages++;
    }

    // Дочитали до страницы, у которой next == null: именно этот случай ломался
    // до правки контракта на этапе 1.
    expect(page.next, isNull);
    expect(pages, greaterThan(1));
  });

  test('ровно один тур помечен текущим', () async {
    // На этом признаке стоит выбор тура при открытии экрана: клиент не
    // считает текущий тур сам, а два «текущих» тура сделали бы выбор
    // зависящим от порядка в ответе.
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    final rounds = await callApi(() => api.v1.v1MatchesRoundsList());

    expect(rounds, isNotEmpty);
    expect(rounds.where((round) => round.isCurrent), hasLength(1));
  });

  test('репозиторий кладёт живой ответ в кеш и читает его обратно', () async {
    // Юнит-тесты держат кеш на фикстурах; здесь проверяется, что через кеш
    // проходят настоящие ответы бэкенда — с датами, `null` в счёте и
    // казахскими названиями.
    final database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);
    final repository = MatchesRepository(
      api: api,
      cache: ResponseCache(database),
      languageCode: AppLanguage.kk.code,
    );
    final config = await callApi(() => api.v1.v1ConfigRetrieve());

    final fresh = await repository.fetchRoundMatches(config.currentRound!);
    final cached = await repository.cachedRoundMatches(config.currentRound!);

    expect(fresh.value, isNotEmpty);
    expect(fresh.isStale, isFalse);
    expect(
      cached!.value.map((match) => match.id),
      fresh.value.map((match) => match.id),
    );
    // Из кеша приходят те же значения, а не строки: дата разобрана обратно в
    // DateTime, названия остались казахскими.
    expect(cached.value.first.kickoffAt, fresh.value.first.kickoffAt);
    expect(cached.value.first.homeTeam.name, fresh.value.first.homeTeam.name);
    expect(cached.isStale, isTrue);
  });

  test('таблица приходит целиком и с уникальными местами', () async {
    // 16 клубов сезона-2026 (§2.3). Дубль места означал бы, что порядок
    // строк на экране зависит от сортировки ответа, а не от данных.
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    final rows = await callApi(() => api.v1.v1StandingsList());
    final positions = rows.map((row) => row.position).toList();

    expect(rows, hasLength(16));
    expect(positions.toSet(), hasLength(16));
    expect(positions, orderedEquals(List.generate(16, (i) => i + 1)));
  });

  test('коды зон в строках и в справочнике живут отдельно', () async {
    // Фиксация расхождения, из-за которого клиент красит таблицу по
    // диапазонам мест: код зоны в строке приходит от парсера, а справочник
    // настраивает администратор. Тест не требует совпадения — он требует,
    // чтобы диапазоны покрывали таблицу и по ним можно было красить.
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    final config = await callApi(() => api.v1.v1ConfigRetrieve());
    final rows = await callApi(() => api.v1.v1StandingsList());

    expect(config.standingZones, isNotEmpty);
    for (final zone in config.standingZones) {
      expect(zone.positionFrom, lessThanOrEqualTo(zone.positionTo));
      expect(zone.color, startsWith('#'));
    }
    // Первое место всегда попадает хотя бы в одну зону — иначе настройка зон
    // на бэкенде не влияет на экран вовсе.
    expect(
      config.standingZones.where(
        (z) => z.positionFrom <= 1 && z.positionTo >= 1,
      ),
      isNotEmpty,
    );
    expect(rows.first.position, 1);
  });

  test('сводка по событиям совпадает со счётом матча', () async {
    // Правило «автогол засчитывается сопернику» выведено из данных, а не из
    // общих соображений, и держится оно только пока источник отдаёт события
    // так же. Фикстуры этого не поймают: они повторяют правило, а не данные.
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    final page = await callApi(
      () => api.v1.v1MatchesList(status: Status.finished),
    );
    final finished = page.results.where((m) => m.homeScore != null).take(10);
    expect(finished, isNotEmpty);

    for (final listed in finished) {
      final match = await callApi(
        () => api.v1.v1MatchesRetrieve(id: listed.id),
      );
      expect(
        tallyFor(match, MatchSide.home).goals,
        match.homeScore,
        reason: 'матч ${match.id}: голы хозяев разошлись со счётом',
      );
      expect(
        tallyFor(match, MatchSide.away).goals,
        match.awayScore,
        reason: 'матч ${match.id}: голы гостей разошлись со счётом',
      );
    }
  });

  test('таймлайн подписан именами, а не идентификаторами', () async {
    // §2.1 требует имён в ленте. Справочник `players[]` обязан покрывать всех
    // участников событий — включая тех, кого нет в заявке матча
    // (`match_participants`, решение этапа 1).
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    final page = await callApi(
      () => api.v1.v1MatchesList(status: Status.finished),
    );
    final match = await callApi(
      () => api.v1.v1MatchesRetrieve(id: page.results.first.id),
    );

    final timeline = matchTimeline(match);
    expect(timeline, isNotEmpty);
    expect(
      timeline.where((entry) => entry.player == null),
      isEmpty,
      reason: 'событие без имени игрока — это §11 «молчаливый отказ»',
    );
  });
}
