import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Повязка капитана или вице-капитана.
///
/// Буква на карточке, слово — скринридеру: «К» вслух не сообщает ничего.
///
/// В ядре, а не в поле состава: повязку рисуют два экрана — поле, где её
/// назначают, и расшифровка очков, где она объясняет удвоение, — и вторая
/// копия разошлась бы с первой на первой же правке цвета.
class Armband extends StatelessWidget {
  /// Создаёт повязку: [short] на карточке, [full] — скринридеру.
  const Armband({required this.short, required this.full, super.key});

  /// Буква повязки.
  final String short;

  /// Полная подпись для скринридера.
  final String full;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Semantics(
      label: full,
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
        decoration: BoxDecoration(
          color: theme.colorScheme.primary,
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        child: ExcludeSemantics(
          child: Text(
            short,
            style: theme.textTheme.labelSmall?.copyWith(
              color: theme.colorScheme.onPrimary,
            ),
          ),
        ),
      ),
    );
  }
}
