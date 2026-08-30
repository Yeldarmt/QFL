import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/fact_row.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Состав команды в матче: старт по амплуа, запас, схема и тренер (§2.1).
///
/// Поле со схемой не рисуется, и это решение kickoff этапа 7 по факту данных:
/// линию игрока источник не отдаёт — `field_position` принимает только
/// `C`, `L`, `R`, `LC`, `RC`, и для схемы «4-2-3-1» расстановка полузащитников
/// по двум линиям была бы догадкой. Схема показывается так, как пришла:
/// строкой.
class MatchLineup extends StatelessWidget {
  /// Создаёт состав одной команды.
  const MatchLineup({required this.team, required this.lineup, super.key});

  /// Команда, чей это состав.
  final TeamShort team;

  /// Разобранный состав.
  final TeamLineup lineup;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final formation = lineup.formation;
    final coach = lineup.coach;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg,
            AppSpacing.lg,
            AppSpacing.lg,
            AppSpacing.sm,
          ),
          child: Text(team.name, style: theme.textTheme.titleMedium),
        ),
        if (formation != null && formation.isNotEmpty)
          FactRow(label: l10n.lineupFormation, value: formation),
        if (coach != null && coach.isNotEmpty)
          FactRow(label: l10n.lineupCoach, value: coach),
        _GroupTitle(title: l10n.lineupStarters),
        for (final (position, entries) in lineup.starters) ...[
          _GroupTitle(title: position.label(l10n), isSubtitle: true),
          for (final entry in entries) _LineupRow(entry: entry),
        ],
        if (lineup.substitutes.isNotEmpty) ...[
          _GroupTitle(title: l10n.lineupSubstitutes),
          for (final entry in lineup.substitutes) _LineupRow(entry: entry),
        ],
      ],
    );
  }
}

class _GroupTitle extends StatelessWidget {
  const _GroupTitle({required this.title, this.isSubtitle = false});

  final String title;
  final bool isSubtitle;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: EdgeInsets.fromLTRB(
        AppSpacing.lg,
        isSubtitle ? AppSpacing.md : AppSpacing.lg,
        AppSpacing.lg,
        AppSpacing.xs,
      ),
      child: Text(
        title,
        style: isSubtitle
            ? theme.textTheme.labelMedium
                ?.copyWith(color: theme.colorScheme.onSurfaceVariant)
            : theme.textTheme.titleSmall,
      ),
    );
  }
}

/// Строка состава: номер, имя, капитанская повязка и стрелки замен.
class _LineupRow extends StatelessWidget {
  const _LineupRow({required this.entry});

  final LineupEntry entry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final player = entry.player;

    return ListTile(
      dense: true,
      // Номер занимает фиксированную ширину, иначе имена не выстраиваются в
      // колонку: у одного игрока номер 7, у другого 77.
      leading: SizedBox(
        width: AppSpacing.xxl,
        child: Text(
          '${entry.slot.jerseyNumber}',
          textAlign: TextAlign.center,
          style: theme.textTheme.titleMedium
              ?.copyWith(color: theme.colorScheme.primary),
        ),
      ),
      title: Text(player?.name ?? l10n.valueMissing),
      subtitle: (entry.slot.isCaptain ?? false)
          ? Text(l10n.lineupCaptain, style: theme.textTheme.labelSmall)
          : null,
      // Замены показаны в составе, а не только в таймлайне (§2.1): иначе,
      // чтобы понять, кто из заявки вышел на поле, пришлось бы вычитывать
      // всю ленту событий.
      trailing: _SubstitutionMarks(entry: entry),
      onTap: player == null
          ? null
          : () => context.push(AppRoutes.player(player.id)),
    );
  }
}

class _SubstitutionMarks extends StatelessWidget {
  const _SubstitutionMarks({required this.entry});

  final LineupEntry entry;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final cameOn = entry.cameOnAt;
    final cameOff = entry.cameOffAt;
    if (cameOn == null && cameOff == null) return const SizedBox.shrink();

    final theme = Theme.of(context);

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (cameOn != null)
          _Mark(
            icon: Icons.arrow_downward,
            minute: cameOn,
            label: l10n.substitutionIn,
            color: theme.colorScheme.primary,
          ),
        if (cameOff != null)
          _Mark(
            icon: Icons.arrow_upward,
            minute: cameOff,
            label: l10n.substitutionOut,
            color: theme.colorScheme.onSurfaceVariant,
          ),
      ],
    );
  }
}

class _Mark extends StatelessWidget {
  const _Mark({
    required this.icon,
    required this.minute,
    required this.label,
    required this.color,
  });

  final IconData icon;
  final int minute;
  final String label;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Padding(
      padding: const EdgeInsets.only(left: AppSpacing.sm),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: AppSpacing.md, semanticLabel: label, color: color),
          Text(
            l10n.matchMinute(minute),
            style: theme.textTheme.labelSmall?.copyWith(color: color),
          ),
        ],
      ),
    );
  }
}
