import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/standings/data/standing_zones.dart';

import '../../support/fixtures.dart' as fixtures;

void main() {
  StandingZone zone(String code, int from, int to) => StandingZone.fromJson(
        fixtures.standingZone(
          code: code,
          name: code,
          color: '#1B7F5A',
          from: from,
          to: to,
        ),
      );

  final zones = [
    zone('champion', 1, 1),
    zone('champions_league', 2, 2),
    zone('conference_league', 3, 4),
    zone('relegation', 15, 16),
  ];

  group('зона по месту в таблице', () {
    test('границы диапазона входят в зону', () {
      expect(zoneForPosition(zones, 3)?.code, 'conference_league');
      expect(zoneForPosition(zones, 4)?.code, 'conference_league');
      expect(zoneForPosition(zones, 15)?.code, 'relegation');
      expect(zoneForPosition(zones, 16)?.code, 'relegation');
    });

    test('место вне зон остаётся без цвета', () {
      // Середина таблицы не окрашивается — это не ошибка, а отсутствие зоны.
      expect(zoneForPosition(zones, 5), isNull);
      expect(zoneForPosition(zones, 14), isNull);
    });

    test('пустой справочник не роняет таблицу', () {
      // Конфиг мог не доехать за потолок `StartupGate`: экран рисуется без
      // цвета.
      expect(zoneForPosition(const [], 1), isNull);
    });

    test('зона ищется по месту, а не по коду из строки таблицы', () {
      // Коды в строке и в справочнике приходят из разных источников и на
      // живых данных расходятся: строка отдаёт `euro_cups`, которого в
      // справочнике нет вовсе. Место — единственный общий язык.
      final row = Standing.fromJson(
        fixtures.standing(
          position: 2,
          teamId: 4,
          teamName: 'Қайрат',
          zone: 'euro_cups',
        ),
      );

      expect(zoneForPosition(zones, row.position)?.code, 'champions_league');
      expect(zones.where((z) => z.code == row.zone), isEmpty);
    });
  });
}
