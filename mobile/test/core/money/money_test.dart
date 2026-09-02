import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/money/money.dart';

void main() {
  group('Money.tryParse', () {
    test('разбирает форму контракта', () {
      expect(Money.parse('12.5').tenths, 125);
      expect(Money.parse('100.0').tenths, 1000);
      expect(Money.parse('0.0'), Money.zero);
    });

    test('дробная часть необязательна', () {
      // Сериализатор всегда пишет её, но `«100»` — та же сумма, и падать на
      // ней было бы придиркой к формату, а не защитой.
      expect(Money.parse('100'), Money.parse('100.0'));
    });

    test('отрицательная сумма разбирается: бюджет уходит в минус', () {
      expect(Money.parse('-4.5').tenths, -45);
      expect(Money.parse('-4.5').isNegative, isTrue);
    });

    test('пробелы по краям не мешают', () {
      expect(Money.parse(' 12.5 '), Money.parse('12.5'));
    });

    test('не сумма — это null, а не ноль', () {
      // Молчаливый ноль показал бы пользователю неверный бюджет вместо
      // честной ошибки разбора.
      for (final garbage in ['', 'abc', '12,5', '12.55', '.5', '12.', '1e3']) {
        expect(Money.tryParse(garbage), isNull, reason: garbage);
      }
    });

    test('Money.parse бросает там, где tryParse отдаёт null', () {
      expect(() => Money.parse('abc'), throwsFormatException);
    });
  });

  group('арифметика точная', () {
    test('пятнадцать цен складываются без накопленной ошибки', () {
      // Тот самый случай, ради которого тип и заведён: в double сумма
      // пятнадцати «6.7» даёт 100.50000000000003 (проверено), и сравнение
      // с бюджетом «100.5» не срабатывает — кнопка «сохранить» не нажимается
      // без видимой пользователю причины.
      final squad = List.filled(15, Money.parse('6.7'));

      expect(squad.sum(), Money.parse('100.5'));
      expect(squad.sum().toString(), '100.5');
    });

    test('остаток бюджета считается вычитанием', () {
      final budget = Money.parse('100.0');
      final spent = [
        Money.parse('12.5'),
        Money.parse('8.1'),
        Money.parse('0.4'),
      ].sum();

      expect(budget - spent, Money.parse('79.0'));
    });

    test('перерасход виден знаком, а не исключением', () {
      // Клиент показывает перерасход подсказкой; отказ выносит бэкенд.
      final left = Money.parse('3.0') - Money.parse('7.5');

      expect(left.isNegative, isTrue);
      expect(left.toString(), '-4.5');
    });

    test('пустой список даёт ноль', () {
      expect(const <Money>[].sum(), Money.zero);
    });

    test('сравнение и сортировка', () {
      expect(Money.parse('12.5') > Money.parse('12.4'), isTrue);
      expect(Money.parse('12.5') >= Money.parse('12.5'), isTrue);
      expect(Money.parse('12.5') < Money.parse('12.6'), isTrue);
      expect(Money.parse('-1.0') <= Money.zero, isTrue);

      final prices = [
        Money.parse('8.0'),
        Money.parse('12.5'),
        Money.parse('4.5'),
      ]..sort();
      expect(prices.map((p) => p.toString()), ['4.5', '8.0', '12.5']);
    });

    test('равные суммы равны и как ключи словаря', () {
      expect(Money.parse('12.5'), Money.parse('12.5'));
      expect(Money.parse('12.5').hashCode, Money.parse('12.5').hashCode);
      expect({Money.parse('12.5'), Money.parse('12.5')}, hasLength(1));
    });
  });

  group('показ пользователю', () {
    test('разделитель дробной части задаёт локаль', () {
      // В казахском и русском это запятая, в английском — точка. Склейка
      // строкой в виджете дала бы точку во всех трёх.
      expect(Money.parse('100.0').format('kk'), '100,0');
      expect(Money.parse('100.0').format('ru'), '100,0');
      expect(Money.parse('100.0').format('en'), '100.0');
    });

    test('знак после запятой всегда один', () {
      // Иначе «100» и «100,0» стояли бы в одном списке рядом.
      expect(Money.parse('8').format('ru'), '8,0');
      expect(Money.parse('8.5').format('ru'), '8,5');
    });

    test('toString — каноническая форма для отправки на бэкенд', () {
      expect(Money.parse('100').toString(), '100.0');
      expect(Money.parse('0.4').toString(), '0.4');
      expect(Money.zero.toString(), '0.0');
      expect(Money.parse('-0.5').toString(), '-0.5');
    });
  });
}
