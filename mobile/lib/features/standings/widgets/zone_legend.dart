import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';

/// Легенда цветовых зон под таблицей.
///
/// Подписи и цвета приходят из `/config/` (§2.2): администратор меняет состав
/// зон без релиза, поэтому легенда собирается из ответа, а не перечислена в
/// коде.
class ZoneLegend extends StatelessWidget {
  /// Создаёт легенду.
  const ZoneLegend({required this.zones, super.key});

  /// Зоны, настроенные на бэкенде.
  final List<StandingZone> zones;

  @override
  Widget build(BuildContext context) {
    if (zones.isEmpty) return const SizedBox.shrink();
    final theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Wrap(
        spacing: AppSpacing.lg,
        runSpacing: AppSpacing.sm,
        children: [
          for (final zone in zones)
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                Container(
                  width: AppSpacing.md,
                  height: AppSpacing.md,
                  decoration: BoxDecoration(
                    // Цвет зоны может не разобраться — тогда лучше пустой
                    // квадрат, чем упавший экран: строка приходит извне.
                    color: parseHexColor(zone.color) ??
                        theme.colorScheme.surfaceContainerHighest,
                    borderRadius: BorderRadius.circular(AppRadius.sm / 3),
                  ),
                ),
                const SizedBox(width: AppSpacing.sm),
                Text(zone.name, style: theme.textTheme.bodySmall),
              ],
            ),
        ],
      ),
    );
  }
}
