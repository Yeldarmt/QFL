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

/// Шапка матча: клубы, счёт, время и статус (§2.1).
///
/// Клуб в шапке — вход в его карточку: §2.3 открывается и отсюда, а не только
/// из таблицы.
class MatchHeader extends ConsumerWidget {
  /// Создаёт шапку матча.
  const MatchHeader({required this.match, super.key});

  /// Матч, который показывает шапка.
  final MatchDetail match;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final leagueTime = ref.watch(leagueTimeProvider);
    final kickoffAt = match.kickoffAt;
    final status = match.status;
    final minute = match.minute;
    final penalties = _penaltyScore;

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: _Club(team: match.homeTeam)),
              _Score(match: match),
              Expanded(child: _Club(team: match.awayTeam)),
            ],
          ),
          if (penalties != null) ...[
            const SizedBox(height: AppSpacing.sm),
            Text(
              l10n.matchPenaltyShootout(penalties.$1, penalties.$2),
              style: theme.textTheme.bodySmall,
            ),
          ],
          const SizedBox(height: AppSpacing.md),
          // Время, минута и статус — отдельными виджетами в ряд, а не одной
          // склеенной строкой: разделитель в тексте был бы пунктуацией мимо
          // ARB, а порядок частей в трёх локалях разный.
          Wrap(
            alignment: WrapAlignment.center,
            spacing: AppSpacing.md,
            children: [
              Text(
                kickoffAt == null
                    ? l10n.matchTimeTbd
                    : leagueTime.formatDayAndTime(kickoffAt, l10n.localeName),
                style: theme.textTheme.bodySmall,
              ),
              if (match.isLive && minute != null)
                Text(
                  l10n.matchMinute(minute),
                  style: theme.textTheme.labelSmall
                      ?.copyWith(color: theme.colorScheme.primary),
                ),
              if (status != null)
                Text(
                  status.label(l10n),
                  style: match.isLive
                      ? theme.textTheme.labelSmall
                          ?.copyWith(color: theme.colorScheme.primary)
                      : theme.textTheme.labelSmall,
                ),
            ],
          ),
        ],
      ),
    );
  }

  /// Счёт послематчевой серии, если она была.
  ///
  /// В лиге серий не бывает, но контракт отдаёт поля, и кубковый матч без них
  /// показывал бы ничью там, где кто-то прошёл дальше.
  (int, int)? get _penaltyScore {
    final home = match.homePenaltyScore;
    final away = match.awayPenaltyScore;
    return home == null || away == null ? null : (home, away);
  }
}

class _Club extends StatelessWidget {
  const _Club({required this.team});

  final TeamShort team;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return InkWell(
      onTap: () => context.push(AppRoutes.team(team.id)),
      borderRadius: BorderRadius.circular(AppRadius.sm),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
        child: Column(
          children: [
            ClubLogo(
              name: team.name,
              logoUrl: team.logoUrl,
              colorHex: team.primaryColor,
              size: AppSpacing.xxl + AppSpacing.lg,
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(
              team.name,
              textAlign: TextAlign.center,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: theme.textTheme.titleSmall,
            ),
          ],
        ),
      ),
    );
  }
}

/// Счёт матча; до начала матча счёта нет, и на его месте стоит тире.
class _Score extends StatelessWidget {
  const _Score({required this.match});

  final MatchDetail match;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final home = match.homeScore;
    final away = match.awayScore;

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
      child: Text(
        // Счёт — одна строка из ARB, а не две цифры со склейкой в коде:
        // разделитель это тоже текст, и в коде ему не место (CLAUDE.md).
        home == null || away == null
            ? l10n.valueMissing
            : l10n.matchScore(home, away),
        style: theme.textTheme.headlineSmall,
      ),
    );
  }
}
