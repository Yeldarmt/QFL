import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/features/fantasy/widgets/form_sparkline.dart';

/// Спарклайн формы в развороте карточки выбора игрока (§8, неделя 8).
///
/// Проверяется то, чего не видно ни по дереву виджетов, ни по `analyze`: что
/// именно легло на холст. Дерево одинаково при любых очках — спарклайн рисует
/// всё сам, и молчаливо пустой холст ничем бы себя не выдал.
void main() {
  Future<void> pump(WidgetTester tester, List<int?> points) =>
      tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Center(
              child: SizedBox(width: 120, child: FormSparkline(points: points)),
            ),
          ),
        ),
      );

  Finder canvas() => find.descendant(
    of: find.byType(FormSparkline),
    matching: find.byType(CustomPaint),
  );

  testWidgets('единственный сыгранный тур рисуется точкой, а не пустотой', (
    tester,
  ) async {
    // Начало серии: посчитан один тур. Это вся форма, которая у игрока есть, и
    // пустой разворот читался бы как «данных нет» — при том что они пришли.
    await pump(tester, const [7]);

    expect(
      canvas(),
      paints
        ..line()
        ..circle(),
    );
  });

  testWidgets('туры идут точками, соединёнными отрезками', (tester) async {
    await pump(tester, const [7, 3]);

    // Первым идёт базовая линия нуля, дальше точка, отрезок к соседу и точка.
    expect(
      canvas(),
      paints
        ..line()
        ..circle()
        ..line()
        ..circle(),
    );
  });

  testWidgets('ни одного сыгранного тура — холст пуст', (tester) async {
    // Не рисуем даже базовую линию: утверждать нечего, а линия читалась бы как
    // форма, прижатая к нулю.
    await pump(tester, const [null, null]);

    expect(canvas(), paintsNothing);
  });
}
