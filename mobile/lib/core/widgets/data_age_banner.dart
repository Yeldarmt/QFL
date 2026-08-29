import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Плашка «данные от HH:MM» (§3.4).
///
/// Появляется, только когда показан кеш и обновить его не удалось: экрана
/// ошибки в этом случае быть не должно — данные у пользователя есть, вопрос
/// лишь в их возрасте.
class DataAgeBanner extends ConsumerWidget {
  /// Создаёт плашку возраста данных.
  const DataAgeBanner({required this.fetchedAt, super.key});

  /// Когда эти данные пришли с бэкенда.
  final DateTime fetchedAt;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    // Время лиги, а не устройства: пользователь сверяет его с временем
    // матчей на этом же экране (решение kickoff этапа 4).
    final leagueTime = ref.watch(leagueTimeProvider);

    return Container(
      width: double.infinity,
      color: theme.colorScheme.surfaceContainerHighest,
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        children: [
          Icon(
            Icons.cloud_off_outlined,
            size: 16,
            color: theme.colorScheme.onSurfaceVariant,
          ),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: Text(
              l10n.dataAsOf(
                leagueTime.formatTime(fetchedAt, l10n.localeName),
              ),
              style: theme.textTheme.bodySmall,
            ),
          ),
        ],
      ),
    );
  }
}
