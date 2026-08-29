import 'package:flutter/material.dart';

/// Состояние без содержимого, которое всё равно можно потянуть для обновления.
///
/// Обычный `Center` жест обновления не ловит: `RefreshIndicator` слушает
/// прокрутку, а прокручивать в пустом экране нечего.
class ScrollableStatus extends StatelessWidget {
  /// Оборачивает состояние в прокручиваемую область.
  const ScrollableStatus({required this.child, super.key});

  /// Что показать по центру экрана.
  final Widget child;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
        builder: (context, constraints) => SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: ConstrainedBox(
            constraints: BoxConstraints(minHeight: constraints.maxHeight),
            child: child,
          ),
        ),
      );
}
