import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Очередь автозамены цифрой: каким по счёту запасной выйдет на поле.
///
/// В ядре, а не в поле состава, по той же причине, что `Armband` и
/// `PositionLabel`: очередь показывают два представления одного состава —
/// карточка на газоне и строка списка, — и человек переключается между ними
/// одним тапом. Разъехавшись, они показывали бы одно правило двумя разными
/// знаками: так и вышло к концу недели 10, круг с цифрой против голой цифры
/// в полтора раза крупнее.
class BenchOrderMark extends StatelessWidget {
  /// Создаёт знак очереди автозамены.
  const BenchOrderMark({required this.order, this.onKit = false, super.key});

  /// Каким по счёту выйдет на замену.
  final int order;

  /// Знак стоит поверх картинки формы.
  ///
  /// Флагом, как у `Armband`: на газоне знак лежит в углу плитки с футболкой,
  /// и цифра, покрашенная от темы, на светлой форме пропала бы — там нужны
  /// своя заливка и контур. В строке списка под знаком обычный фон экрана, и
  /// обводка на нём выглядела бы наклейкой.
  final bool onKit;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final digit = Text(
      '$order',
      style: theme.textTheme.labelSmall?.copyWith(
        color: theme.colorScheme.onSurfaceVariant,
      ),
    );

    if (!onKit) return digit;

    return Container(
      alignment: Alignment.center,
      width: AppSizes.squadSlotMark,
      height: AppSizes.squadSlotMark,
      decoration: BoxDecoration(
        color: theme.colorScheme.surfaceContainerHighest,
        shape: BoxShape.circle,
        border: Border.all(color: theme.colorScheme.onSurfaceVariant),
      ),
      // Форма круглая против прямоугольника повязки: очередь и повязка стоят в
      // противоположных углах одной плитки, и различаться им лучше не только
      // местом.
      child: digit,
    );
  }
}
