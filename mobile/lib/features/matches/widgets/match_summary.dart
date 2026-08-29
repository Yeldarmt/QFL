import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Сводка матча по событиям: голы и карточки обеих команд (§2.1).
///
/// «Базовая статистика» §2.1 здесь — ровно то, что есть в данных: владения,
/// ударов и офсайдов источник не отдаёт вовсе (решение kickoff этапа 7).
/// Строка сводки читается как «хозяева — показатель — гости», поэтому цифры
/// стоят по краям, а подпись между ними.
class MatchSummary extends StatelessWidget {
  /// Создаёт сводку матча.
  const MatchSummary({required this.match, super.key});

  /// Матч, по событиям которого считается сводка.
  final MatchDetail match;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final home = tallyFor(match, MatchSide.home);
    final away = tallyFor(match, MatchSide.away);

    return Column(
      children: [
        _SummaryRow(
          label: l10n.statGoals,
          home: home.goals,
          away: away.goals,
        ),
        _SummaryRow(
          label: l10n.statYellowCards,
          home: home.yellowCards,
          away: away.yellowCards,
        ),
        _SummaryRow(
          label: l10n.statRedCards,
          home: home.redCards,
          away: away.redCards,
        ),
        _SummaryRow(
          label: l10n.statSubstitutions,
          home: home.substitutions,
          away: away.substitutions,
        ),
      ],
    );
  }
}

class _SummaryRow extends StatelessWidget {
  const _SummaryRow({
    required this.label,
    required this.home,
    required this.away,
  });

  final String label;
  final int home;
  final int away;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        children: [
          Text('$home', style: theme.textTheme.titleMedium),
          Expanded(
            child: Text(
              label,
              textAlign: TextAlign.center,
              style: theme.textTheme.bodyMedium
                  ?.copyWith(color: theme.colorScheme.onSurfaceVariant),
            ),
          ),
          Text('$away', style: theme.textTheme.titleMedium),
        ],
      ),
    );
  }
}
