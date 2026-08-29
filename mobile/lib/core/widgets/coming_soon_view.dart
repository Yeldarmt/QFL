import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Экран раздела, который появится позже.
///
/// Роут при этом настоящий и адресуемый: заглушка меняется на экран, а
/// навигация, диплинки и восстановление состояния уже работают.
class ComingSoonView extends StatelessWidget {
  /// Создаёт заглушку раздела.
  const ComingSoonView({required this.icon, super.key});

  /// Иконка раздела — та же, что в нижней навигации.
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 48, color: theme.colorScheme.onSurfaceVariant),
            const SizedBox(height: AppSpacing.lg),
            Text(l10n.comingSoonTitle, style: theme.textTheme.titleMedium),
            const SizedBox(height: AppSpacing.sm),
            Text(
              l10n.comingSoonBody,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }
}
