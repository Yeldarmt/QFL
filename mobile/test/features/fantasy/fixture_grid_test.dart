import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/fixture_grid.dart';

/// Разбивка туров серии на полосы для сетки FDR (критерии приёмки этапа 1
/// недели 12b).
FantasyRoundShort _round(int number) => FantasyRoundShort(
  id: number,
  round: number,
  deadlineAt: DateTime.utc(2026, 1, number),
  fixtures: const [],
);

void main() {
  test('полосы идут по fixtureGridBandSize турам подряд, от первого к '
      'последнему', () {
    // Вход намеренно не по порядку: `FantasySeries.rounds` не гарантирует
    // сортировку, а листание полос обязано идти от первого тура серии.
    final bands = fixtureGridBands([
      _round(3),
      _round(1),
      _round(2),
      _round(4),
    ]);

    expect(bands, hasLength(2));
    expect(bands[0].map((r) => r.round), [1, 2, 3]);
    expect(bands[1].map((r) => r.round), [4]);
  });

  test('туров ровно на одну полосу — полоса одна и не пустая', () {
    final bands = fixtureGridBands([_round(1), _round(2), _round(3)]);

    expect(bands, hasLength(1));
    expect(bands.single.map((r) => r.round), [1, 2, 3]);
  });

  test('туров меньше полосы — одна неполная полоса, а не отказ', () {
    final bands = fixtureGridBands([_round(6), _round(5)]);

    expect(bands, hasLength(1));
    expect(bands.single.map((r) => r.round), [5, 6]);
  });

  test('пустая серия — полос нет', () {
    expect(fixtureGridBands(const []), isEmpty);
  });
}
