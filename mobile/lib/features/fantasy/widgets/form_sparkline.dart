import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Форма игрока по турам серии: ломаная из очков за последние туры.
///
/// Свой `CustomPainter`, а не пакет графиков: рисунок — одна ломаная без осей,
/// подписей, легенды и жестов, и §11 не даёт брать зависимость под задачу,
/// которая решается сорока строками. Пакет пришлось бы ещё и настраивать под
/// тему — цвета здесь приходят из `ColorScheme`, а не задаются числами.
///
/// **Пропущенный тур рвёт линию, а не опускает её на ноль.** `null` в позиции
/// означает «не играл», и соединить соседей через него значило бы нарисовать
/// провал результативности там, где игрока просто не было на поле. Ровно то же
/// различие сервер держит в среднем по форме: оно считается по СЫГРАННЫМ турам.
///
/// **Единственный сыгранный тур рисуется точкой.** В начале серии это вся
/// форма, которая у игрока есть, и пустой разворот вместо неё читался бы как
/// «данных нет» — при том что сервер их прислал.
///
/// Только в развороте карточки выбора, не в строке (решение kickoff этапа 6
/// недели 8): в строке стоит среднее числом — то самое, по которому сортирует
/// сервер, — и порядок списка объясняется видимым значением.
class FormSparkline extends StatelessWidget {
  /// Создаёт спарклайн формы.
  const FormSparkline({required this.points, super.key});

  /// Очки по турам от раннего к позднему; `null` — тур не сыгран.
  final List<int?> points;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return SizedBox(
      height: AppSizes.sparklineHeight,
      child: CustomPaint(
        painter: _SparklinePainter(
          points: points,
          line: theme.colorScheme.primary,
          baseline: theme.colorScheme.outlineVariant,
        ),
        // Бесконечная ширина: спарклайн занимает всё, что даёт разворот.
        child: const SizedBox.expand(),
      ),
    );
  }
}

class _SparklinePainter extends CustomPainter {
  const _SparklinePainter({
    required this.points,
    required this.line,
    required this.baseline,
  });

  final List<int?> points;
  final Color line;
  final Color baseline;

  /// Толщина ломаной и диаметр точки сыгранного тура.
  static const _strokeWidth = 2.0;
  static const _dotRadius = 2.5;

  @override
  void paint(Canvas canvas, Size size) {
    final played = points.whereType<int>().toList();
    if (played.isEmpty) return;

    // Ноль всегда внутри шкалы: без него ломаная из одних положительных очков
    // прижималась бы к низу и читалась как падение к нулю, которого не было.
    final lowest = <int>[...played, 0].reduce((a, b) => a < b ? a : b);
    final highest = <int>[...played, 0].reduce((a, b) => a > b ? a : b);
    final span = highest - lowest;

    double y(int value) {
      // Плоская форма (все туры с одинаковым результатом) рисуется по центру:
      // делить на нулевой размах нечем, а показать её всё равно надо.
      if (span == 0) return size.height / 2;
      const top = _dotRadius;
      final bottom = size.height - _dotRadius;
      return bottom - (value - lowest) / span * (bottom - top);
    }

    // Единственный тур серии: шагов между турами нет, делить ширину не на что —
    // точка встаёт по центру.
    final single = points.length == 1;
    final step = single ? 0.0 : size.width / (points.length - 1);
    double x(int index) => single ? size.width / 2 : index * step;

    final zero = y(0);
    canvas.drawLine(
      Offset(0, zero),
      Offset(size.width, zero),
      Paint()
        ..color = baseline
        ..strokeWidth = 1,
    );

    final stroke = Paint()
      ..color = line
      ..strokeWidth = _strokeWidth
      ..strokeCap = StrokeCap.round
      ..strokeJoin = StrokeJoin.round
      ..style = PaintingStyle.stroke;
    final dot = Paint()..color = line;

    // Ломаная ведётся отрезками между СОСЕДНИМИ сыгранными турами: пропуск
    // обрывает её и начинает следующий кусок заново.
    Offset? previous;
    for (var index = 0; index < points.length; index++) {
      final value = points[index];
      if (value == null) {
        previous = null;
        continue;
      }
      final current = Offset(x(index), y(value));
      if (previous != null) canvas.drawLine(previous, current, stroke);
      canvas.drawCircle(current, _dotRadius, dot);
      previous = current;
    }
  }

  @override
  bool shouldRepaint(_SparklinePainter old) =>
      old.line != line ||
      old.baseline != baseline ||
      !listEquals(old.points, points);
}
