import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Подпись и значение одного факта шапки фэнтези.
///
/// Общий для двух шапок: «Моей команды» (бюджет, трансферы, отсчёт) и экрана
/// трансферов (бесплатные, цена правки, бюджет). Колонкой, а не строкой: факты
/// стоят рядом по три в ряд, и `FactRow` из `core/widgets` для этого не
/// годится — он строит строку «подпись слева, значение справа» на всю ширину.
///
/// В `features/fantasy/`, а не в ядре: обе шапки — экраны фэнтези, и ядру этот
/// ритм пока не нужен ни одному другому.
class HeaderFact extends StatelessWidget {
  /// Создаёт факт шапки.
  const HeaderFact({
    required this.label,
    this.value,
    this.child,
    this.hint,
    this.isAlert = false,
    super.key,
  });

  /// Подпись факта.
  final String label;

  /// Значение строкой; `null` — значение рисует [child].
  final String? value;

  /// Значение виджетом: тикающий отсчёт вместо текста.
  final Widget? child;

  /// Строка под значением: чем правка обернётся; `null` — нечем.
  final String? hint;

  /// Подсказка про потерю очков, а не про состояние: другой цвет.
  final bool isAlert;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final value = this.value;
    final hint = this.hint;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: theme.textTheme.labelSmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: AppSpacing.xs),
        if (value != null)
          Text(value, style: theme.textTheme.titleMedium)
        else
          ?child,
        if (hint != null)
          Text(
            hint,
            style: theme.textTheme.labelSmall?.copyWith(
              color: isAlert
                  ? theme.colorScheme.error
                  : theme.colorScheme.onSurfaceVariant,
            ),
          ),
      ],
    );
  }
}
