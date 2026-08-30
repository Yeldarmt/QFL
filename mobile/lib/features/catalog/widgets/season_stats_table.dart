import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Статистика сезона в карточке игрока (§2.3).
///
/// Набор показателей зависит от амплуа: вратарю нужны сухие матчи и
/// пропущенные, полевому — голы, пасы и пенальти. Показывать всем всё значит
/// писать вратарю «0 голов, 0 голевых передач»; показывать только ненулевое —
/// менять сетку от игрока к игроку, и тогда двоих уже не сравнить.
/// Тот же разрез понадобится `ScoringRules` на неделе 6 (§3.3).
class SeasonStatsTable extends StatelessWidget {
  /// Создаёт таблицу статистики.
  const SeasonStatsTable({
    required this.stats,
    required this.position,
    super.key,
  });

  /// Статистика за один сезон.
  final PlayerSeasonStats stats;

  /// Амплуа игрока — от него зависит набор показателей.
  final PositionEnum position;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (label, value) in _rows(l10n))
          _StatRow(label: label, value: value),
      ],
    );
  }

  List<(String, int)> _rows(AppL10n l10n) => [
        (l10n.statAppearances, stats.appearances ?? 0),
        (l10n.statStarts, stats.starts ?? 0),
        // Минуты выведены из замен: источник их не отдаёт (описание поля в
        // контракте). Показываем как есть — это лучшая оценка, которая есть.
        (l10n.statMinutes, stats.minutesPlayed ?? 0),
        if (position == PositionEnum.gk) ...[
          (l10n.statCleanSheets, stats.cleanSheets ?? 0),
          (l10n.statGoalsConceded, stats.goalsConceded ?? 0),
        ] else ...[
          (l10n.statGoals, stats.goals ?? 0),
          (l10n.statAssists, stats.assists ?? 0),
          (l10n.statPenaltiesScored, stats.penaltiesScored ?? 0),
        ],
        (l10n.statYellowCards, stats.yellowCards ?? 0),
        (l10n.statRedCards, stats.redCards ?? 0),
      ];
}

class _StatRow extends StatelessWidget {
  const _StatRow({required this.label, required this.value});

  final String label;
  final int value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.spaceBetween,
        children: [
          Expanded(
            child: Text(
              label,
              style: theme.textTheme.bodyMedium
                  ?.copyWith(color: theme.colorScheme.onSurfaceVariant),
            ),
          ),
          Text('$value', style: theme.textTheme.titleMedium),
        ],
      ),
    );
  }
}
