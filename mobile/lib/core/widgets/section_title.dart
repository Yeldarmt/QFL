import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Заголовок секции списка с необязательным счётчиком справа.
///
/// В ядре, а не в поле состава: заголовок пишут четыре места в двух фичах —
/// собранное поле, собираемое (`AssemblyField`) и обе секции экрана очков.
/// Пока он жил в `squad_field.dart`, экран очков тянул поле состава целиком
/// ради одной строки, а вторая копия разошлась бы с первой в размере шрифта
/// раньше, чем это заметили бы.
class SectionTitle extends StatelessWidget {
  /// Создаёт заголовок секции.
  const SectionTitle({required this.title, this.trailing, super.key});

  /// Текст заголовка.
  final String title;

  /// Счётчик справа; `null` — его нет.
  final String? trailing;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final trailing = this.trailing;

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.sm,
        AppSpacing.lg,
        0,
      ),
      child: Row(
        children: [
          Expanded(child: Text(title, style: theme.textTheme.titleSmall)),
          if (trailing != null)
            Text(
              trailing,
              style: theme.textTheme.labelMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
        ],
      ),
    );
  }
}
