import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/time/countdown.dart';

void main() {
  group('остаток до момента', () {
    final deadline = DateTime.utc(2026, 9, 5, 15);

    test('считается от текущего момента', () {
      expect(
        remainingUntil(deadline, DateTime.utc(2026, 9, 5, 13, 30)),
        const Duration(hours: 1, minutes: 30),
      );
    });

    test('прошедший момент даёт ноль, а не отрицательное время', () {
      // Иначе «минус две минуты» пришлось бы разбирать в каждом вызывающем, а
      // при первой забытой проверке пользователь увидел бы отсчёт назад.
      expect(
        remainingUntil(deadline, DateTime.utc(2026, 9, 5, 15, 2)),
        Duration.zero,
      );
    });

    test('ровно момент — уже ноль', () {
      expect(remainingUntil(deadline, deadline), Duration.zero);
    });
  });

}
