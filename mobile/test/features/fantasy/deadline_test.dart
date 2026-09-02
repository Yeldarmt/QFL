import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/features/fantasy/data/deadline.dart';

void main() {
  group('точность показа', () {
    test('больше суток — дни и часы', () {
      expect(
        scaleFor(const Duration(days: 3, hours: 4)),
        CountdownScale.days,
      );
    });

    test('ровно сутки показываются днями', () {
      // На границе выигрывает более крупная шкала: иначе «1 күн 0 сағ»
      // превращалось бы в «24 сағ 0 мин» и обратно на соседних тиках.
      expect(scaleFor(const Duration(days: 1)), CountdownScale.days);
    });

    test('от часа до суток — часы и минуты', () {
      expect(
        scaleFor(const Duration(hours: 23, minutes: 59)),
        CountdownScale.hours,
      );
      expect(scaleFor(const Duration(hours: 1)), CountdownScale.hours);
    });

    test('меньше часа — минуты и секунды', () {
      expect(
        scaleFor(const Duration(minutes: 59, seconds: 59)),
        CountdownScale.minutes,
      );
      expect(scaleFor(Duration.zero), CountdownScale.minutes);
    });
  });
}
