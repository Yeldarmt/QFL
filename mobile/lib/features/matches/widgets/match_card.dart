import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Карточка матча в списке тура (§2.1).
///
/// Счёт показывается, когда он есть; до начала матча его место занимает
/// время начала в подвале карточки. Логотипов клубов в репозитории нет
/// (§11), поэтому клуб обозначает монограмма.
class MatchCard extends ConsumerWidget {
  /// Создаёт карточку матча.
  const MatchCard({required this.match, super.key});

  /// Матч, который показывает карточка.
  final MatchList match;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);

    return Material(
      color: theme.colorScheme.surface,
      borderRadius: BorderRadius.circular(AppRadius.md),
      child: InkWell(
        onTap: () => context.push(AppRoutes.match(match.id)),
        borderRadius: BorderRadius.circular(AppRadius.md),
        child: Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _TeamRow(team: match.homeTeam, score: match.homeScore),
              const SizedBox(height: AppSpacing.sm),
              _TeamRow(team: match.awayTeam, score: match.awayScore),
              const SizedBox(height: AppSpacing.md),
              _MatchFooter(match: match),
            ],
          ),
        ),
      ),
    );
  }
}

class _TeamRow extends StatelessWidget {
  const _TeamRow({required this.team, required this.score});

  final TeamShort team;
  final int? score;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final score = this.score;

    return Row(
      children: [
        ClubLogo(
          name: team.name,
          logoUrl: team.logoUrl,
          colorHex: team.primaryColor,
          size: 28,
        ),
        const SizedBox(width: AppSpacing.md),
        Expanded(
          child: Text(
            // Название уже локализовано бэкендом по `Accept-Language`:
            // выбирать поле по языку на клиенте значило бы держать вторую
            // реализацию той же логики.
            team.name,
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: theme.textTheme.titleSmall,
          ),
        ),
        if (score != null) ...[
          const SizedBox(width: AppSpacing.sm),
          Text('$score', style: theme.textTheme.titleMedium),
        ],
      ],
    );
  }
}

/// Подвал карточки: когда матч играется и в каком он состоянии.
class _MatchFooter extends ConsumerWidget {
  const _MatchFooter({required this.match});

  final MatchList match;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final leagueTime = ref.watch(leagueTimeProvider);
    final kickoffAt = match.kickoffAt;
    final status = match.status;
    final minute = match.minute;

    return Row(
      children: [
        Flexible(
          child: Text(
            kickoffAt == null
                // Времени нет вовсе — тур в календаре есть, а расписание
                // ещё не опубликовано.
                ? l10n.matchTimeTbd
                : leagueTime.formatDayAndTime(kickoffAt, l10n.localeName),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: theme.textTheme.bodySmall,
          ),
        ),
        if (kickoffAt != null && (match.isScheduleTentative ?? false))
          _FooterPart(
            child: Text(
              l10n.matchTimeTbd,
              style: theme.textTheme.bodySmall,
            ),
          ),
        if (match.isLive && minute != null)
          _FooterPart(
            child: Text(
              l10n.matchMinute(minute),
              style: theme.textTheme.labelSmall
                  ?.copyWith(color: theme.colorScheme.primary),
            ),
          ),
        if (status != null)
          _FooterPart(
            child: Text(
              status.label(l10n),
              style: match.isLive
                  ? theme.textTheme.labelSmall
                      ?.copyWith(color: theme.colorScheme.primary)
                  : theme.textTheme.labelSmall,
            ),
          ),
      ],
    );
  }
}

/// Часть подвала с точкой-разделителем перед ней.
///
/// Разделитель — иконка, а не символ в строке: пользовательский текст
/// собирается только в ARB, и склейка «время · статус» в коде обходила бы
/// это правило.
class _FooterPart extends StatelessWidget {
  const _FooterPart({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
          child: Icon(
            Icons.circle,
            size: 3,
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        child,
      ],
    );
  }
}
