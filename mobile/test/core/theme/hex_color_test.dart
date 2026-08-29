import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/theme/hex_color.dart';

void main() {
  group('parseHexColor', () {
    test('разбирает цвет с решёткой и без', () {
      expect(parseHexColor('#1B7F5A'), const Color(0xFF1B7F5A));
      expect(parseHexColor('1B7F5A'), const Color(0xFF1B7F5A));
    });

    test('непрозрачность добавляется, а не берётся из строки', () {
      // Бэкенд отдаёт `#RRGGBB` (max_length=7), альфы в строке нет — цвет без
      // явной непрозрачности вышел бы полностью прозрачным.
      expect(parseHexColor('#000000')!.a, 1.0);
    });

    test('на мусоре возвращает null, а не чёрный', () {
      expect(parseHexColor(null), isNull);
      expect(parseHexColor(''), isNull);
      expect(parseHexColor('#12345'), isNull);
      expect(parseHexColor('#ZZZZZZ'), isNull);
    });
  });
}
