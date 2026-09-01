import 'package:flutter/material.dart';

/// Состояние без содержимого, которое всё равно можно потянуть для обновления.
///
/// Обычный `Center` жест обновления не ловит: `RefreshIndicator` слушает
/// прокрутку, а прокручивать в пустом экране нечего.
class ScrollableStatus extends StatelessWidget {
  /// Оборачивает состояние в прокручиваемую область.
  const ScrollableStatus({required this.child, this.controller, super.key});

  /// Что показать по центру экрана.
  final Widget child;

  /// Чужой контроллер прокрутки; `null` — область управляет собой сама.
  ///
  /// Нужен внутри модального листа: `DraggableScrollableSheet` закрывается
  /// потягиванием вниз ЧЕРЕЗ свой контроллер, и пустое состояние без него
  /// перестаёт закрываться жестом ровно тогда, когда в листе ничего нет.
  final ScrollController? controller;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
    builder: (context, constraints) => SingleChildScrollView(
      controller: controller,
      physics: const AlwaysScrollableScrollPhysics(),
      child: ConstrainedBox(
        constraints: BoxConstraints(minHeight: constraints.maxHeight),
        child: child,
      ),
    ),
  );
}
