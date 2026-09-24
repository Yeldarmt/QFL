import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';

/// Знак-квадратик со значением шкалы: число сложности соперника, буква формы.
///
/// Общим виджетом, а не копией на каждом экране: рецепт («квадрат 18×18,
/// радиус 4, значение по центру, цвет — заливка, вслух — слово») уже был
/// написан дважды, и третья копия расходилась бы с первыми молча. Цвет букв
/// здесь ПРАВИЛО, а не параметр: заливка приходит из БД и бывает какой угодно
/// — от тёмно-бордового до светло-зелёного, — и подпись, зашитая белой,
/// читается на такой шкале через раз.
class ScaleBadge extends StatelessWidget {
  /// Создаёт знак со значением [value] на заливке [color].
  const ScaleBadge({
    required this.value,
    required this.color,
    required this.semanticsLabel,
    super.key,
  });

  /// Что написано на знаке: число 1–5 или буква результата.
  final String value;

  /// Заливка знака.
  final Color color;

  /// Как знак звучит вслух: цвет скринридер не произносит, а дальтонику он не
  /// говорит ничего, поэтому значение обязано называться словом.
  final String semanticsLabel;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Semantics(
      label: semanticsLabel,
      child: ExcludeSemantics(
        child: Container(
          width: AppSizes.scaleBadge,
          height: AppSizes.scaleBadge,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: color,
            borderRadius: BorderRadius.circular(AppRadius.xs),
          ),
          child: Text(
            value,
            style: theme.textTheme.labelSmall?.copyWith(
              color: readableOn(color),
            ),
          ),
        ),
      ),
    );
  }
}
