import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/transfer_preview.dart';

/// Состав из пятнадцати, начинающийся с [first].
Set<int> _squad(int first) => {for (var id = first; id < first + 15; id++) id};

void main() {
  group('предпросмотр цены трансферов', () {
    test('состав не менялся — трансферов нет и цены нет', () {
      final preview = TransferPreview.of(
        squad: _squad(1),
        baseline: _squad(1).toList(),
        free: 1,
        isWildcard: false,
      );

      expect(
        preview,
        const TransferPreview(transfers: 0, cost: 0, freeLeft: 1),
      );
    });

    test('первый трансфер при одном бесплатном ничего не стоит', () {
      final preview = TransferPreview.of(
        squad: {..._squad(1)}
          ..remove(1)
          ..add(99),
        baseline: _squad(1).toList(),
        free: 1,
        isWildcard: false,
      );

      expect(
        preview,
        const TransferPreview(transfers: 1, cost: 0, freeLeft: 0),
      );
    });

    test('второй трансфер при одном бесплатном стоит четыре очка', () {
      // Критерий приёмки этапа: цену второго трансфера человек видит ДО
      // подтверждения. Формула — та же, что у движка (`price_transfers`), и
      // равенство их чисел проверено по контракту в тестах бэкенда.
      final preview = TransferPreview.of(
        squad: {..._squad(1)}
          ..removeAll([1, 2])
          ..addAll([98, 99]),
        baseline: _squad(1).toList(),
        free: 1,
        isWildcard: false,
      );

      expect(
        preview,
        const TransferPreview(transfers: 2, cost: transferPenalty, freeLeft: 0),
      );
    });

    test('Wildcard отменяет штраф и не тратит накопленные бесплатные', () {
      final preview = TransferPreview.of(
        squad: {..._squad(1)}
          ..removeAll([1, 2, 3])
          ..addAll([97, 98, 99]),
        baseline: _squad(1).toList(),
        free: 2,
        isWildcard: true,
      );

      expect(
        preview,
        const TransferPreview(transfers: 3, cost: 0, freeLeft: 2),
      );
    });

    test('сбор команды — не пятнадцать трансферов', () {
      // Пустой базовый набор движок читает как сбор команды и трансферов не
      // пишет вовсе (`record_transfers`). Посчитай клиент дифф против пустоты
      // — первый экран нового пользователя обещал бы ему минус 56 очков.
      final preview = TransferPreview.of(
        squad: _squad(1),
        baseline: const [],
        free: 1,
        isWildcard: false,
      );

      expect(
        preview,
        const TransferPreview(transfers: 0, cost: 0, freeLeft: 1),
      );
    });

    test('вернувшийся игрок трансфера не стоит', () {
      // Дифф считается множеством, а не последовательностью правок
      // (`record_transfers`): убрал и вернул — не сделал ничего.
      final preview = TransferPreview.of(
        squad: _squad(1),
        baseline: _squad(1).toList().reversed.toList(),
        free: 0,
        isWildcard: false,
      );

      expect(
        preview,
        const TransferPreview(transfers: 0, cost: 0, freeLeft: 0),
      );
    });

    test('открытого тура нет — считать нечего, а не ноль', () {
      expect(
        TransferPreview.of(
          squad: _squad(1),
          baseline: null,
          free: null,
          isWildcard: false,
        ),
        isNull,
      );
    });

    test('Wildcard узнаётся среди фишек тура', () {
      expect(isWildcard(ChipEnum.wildcard), isTrue);
      expect(isWildcard(ChipEnum.benchBoost), isFalse);
      expect(isWildcard(null), isFalse);
    });
  });
}
