import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Строка «подпись — значение» в карточке клуба и в карточке игрока.
///
/// Виджет один на оба экрана, потому что показывает он одно и то же: факт о
/// сущности справочника. Двумя копиями он уже успел разойтись — на клубе
/// подпись и значение склеивались двоеточием, на игроке стояли раздельными
/// колонками, и один и тот же факт выглядел по-разному в двух тапах друг от
/// друга. Заодно уходит склейка строк: двоеточие в `'$label: $value'` — это
/// пунктуация, зашитая мимо ARB.
class FactRow extends StatelessWidget {
  /// Создаёт строку факта.
  const FactRow({
    required this.label,
    required this.value,
    this.badge,
    super.key,
  });

  /// Подпись факта — из ARB.
  final String label;

  /// Значение — приходит с бэкенда уже на языке интерфейса.
  final String value;

  /// Пометка справа от значения: признак легионера (§3.3).
  final String? badge;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final mark = badge;

    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        children: [
          Expanded(
            child: Text(
              label,
              style: theme.textTheme.bodyMedium
                  ?.copyWith(color: theme.colorScheme.onSurfaceVariant),
            ),
          ),
          Flexible(child: Text(value, style: theme.textTheme.titleMedium)),
          if (mark != null) ...[
            const SizedBox(width: AppSpacing.sm),
            Chip(
              label: Text(mark),
              labelStyle: theme.textTheme.labelSmall,
              visualDensity: VisualDensity.compact,
              padding: EdgeInsets.zero,
            ),
          ],
        ],
      ),
    );
  }
}
