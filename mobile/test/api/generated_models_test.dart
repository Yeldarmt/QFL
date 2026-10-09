import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';

/// Разбор ответов бэкенда сгенерированными моделями.
///
/// Фикстуры в `test/fixtures/` — не выдумка, а сохранённые ответы живого API:
/// схема считается источником правды контракта, и если она разойдётся с тем,
/// что бэкенд отдаёт, падать должно здесь, а не на экране у пользователя.
Map<String, dynamic> _fixture(String name) =>
    jsonDecode(File('test/fixtures/$name.json').readAsStringSync())
        as Map<String, dynamic>;

void main() {
  group('Config', () {
    test('ответ /api/v1/config/ разбирается в типизированную модель', () {
      final config = Config.fromJson(_fixture('config'));

      expect(config.defaultLanguage, 'kk');
      expect(config.languages, ['kk', 'ru', 'en']);
      expect(config.timezone, 'Asia/Almaty');
      expect(config.tournament?.nameKk, isNotEmpty);
      expect(config.standingZones, isNotEmpty);
    });

    test('пустой турнир и незаполненный сезон разбираются как null', () {
      // Свежая база до первого ingest: турнира ещё нет, сезон неизвестен.
      // Схема объявляет поля nullable — клиент обязан пережить их отсутствие.
      final config = Config.fromJson({
        'min_app_version': '1.0.0',
        'store_url_ios': '',
        'store_url_android': '',
        'club_logos_enabled': false,
        'club_kit_images_enabled': false,
        'player_photos_enabled': false,
        'apple_sign_in_enabled': false,
        'telegram_client_id': '',
        'telegram_sign_in_platforms': <String>[],
        'languages': ['kk'],
        'default_language': 'kk',
        'timezone': 'Asia/Almaty',
        'tournament': null,
        'current_season': null,
        'current_round': null,
        'rounds_total': null,
        'standing_zones': <dynamic>[],
        'fixture_difficulty': <dynamic>[],
      });

      expect(config.tournament, isNull);
      expect(config.currentSeason, isNull);
      expect(config.currentRound, isNull);
      expect(config.roundsTotal, isNull);
    });
  });

  group('PaginatedMatchListList', () {
    test('последняя страница с next == null разбирается без исключения', () {
      final page = PaginatedMatchListList.fromJson(
        _fixture('matches_last_page'),
      );

      expect(page.next, isNull);
      expect(page.results, isNotEmpty);
    });

    test('первая страница отдаёт ссылку на следующую', () {
      final page = PaginatedMatchListList.fromJson(
        _fixture('matches_first_page'),
      );

      expect(page.next, isNotNull);
      expect(page.results, isNotEmpty);
    });
  });

  group('Stadium', () {
    test('незаполненный тип поля разбирается как null, а не падает', () {
      // Ради этого случая этап 1 менял контракт: у стадиона без известного
      // покрытия API отдаёт field_type: null, и схема обещает ровно это.
      final stadium = Stadium.fromJson({
        'id': 1,
        'name': 'Стадион без данных',
        'name_ru': 'Стадион без данных',
        'city': 'Алматы',
        'field_type': null,
      });

      expect(stadium.fieldType, isNull);
    });

    test('известный тип поля разбирается в enum', () {
      final stadium = Stadium.fromJson({
        'id': 2,
        'name': 'Астана Арена',
        'name_ru': 'Астана Арена',
        'city': 'Астана',
        'field_type': 'artificial',
      });

      expect(stadium.fieldType, FieldTypeEnum.artificial);
    });
  });

  test('незнакомое значение enum не роняет разбор', () {
    // Бэкенд может завести новый статус матча раньше, чем выйдет релиз
    // приложения: старая сборка обязана дочитать ответ, а не упасть на нём.
    final results =
        _fixture('matches_last_page')['results'] as List<dynamic>;
    final match = MatchList.fromJson({
      ...results.first as Map<String, dynamic>,
      'status': 'какой-то_новый_статус',
    });

    expect(match.status, StatusEnum.$unknown);
  });
}
