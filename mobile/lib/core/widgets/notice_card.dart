import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Плашка с сообщением на приподнятой поверхности.
///
/// В ядре, а не в экране, потому что рецепт поверхности успел разойтись на две
/// копии: поле состава рисует ею наследование, закрытый тур и несохранённое
/// (`squad_field.dart`), а настройки пушей — выключенные на уровне системы
/// уведомления. Копии уже начали расходиться в мелочи: одна брала цвет ролью
/// `secondaryContainer`, другая `surfaceContainerHighest` — в теме это один и
/// тот же `AppColors.surfaceRaised`, то есть две плашки рисовались одинаково
/// через разные роли, и первая же смена палитры развела бы их молча.
///
/// Виджет держит только поверхность и цвет текста на ней; содержимое —
/// строка с иконкой, заголовок с пояснением — остаётся у места вызова: оно
/// у каждой плашки своё, и параметризовать его значило бы завести виджет с
/// пятью необязательными слотами вместо двух простых.
class NoticeCard extends StatelessWidget {
  /// Создаёт плашку.
  const NoticeCard({
    required this.child,
    this.isAlert = false,
    this.margin,
    super.key,
  });

  /// Содержимое плашки.
  final Widget child;

  /// Плашка про непорядок, а не про состояние: другой цвет.
  final bool isAlert;

  /// Внешние отступы; `null` — плашка прижата к своему месту в списке.
  final EdgeInsetsGeometry? margin;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final background = isAlert
        ? theme.colorScheme.errorContainer
        : theme.colorScheme.secondaryContainer;
    final foreground = isAlert
        ? theme.colorScheme.onErrorContainer
        : theme.colorScheme.onSecondaryContainer;

    return Container(
      margin: margin,
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      // Цвет текста и иконок задаётся здесь, а не в каждом содержимом: иначе
      // место вызова обязано было бы знать, какая роль палитры сейчас под ним.
      child: IconTheme(
        data: IconThemeData(color: foreground, size: AppSizes.noticeIcon),
        child: DefaultTextStyle(
          style: (theme.textTheme.bodySmall ?? const TextStyle()).copyWith(
            color: foreground,
          ),
          child: child,
        ),
      ),
    );
  }
}
