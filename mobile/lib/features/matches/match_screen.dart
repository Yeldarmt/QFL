import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/features/matches/matches_providers.dart';
import 'package:qfl/features/matches/widgets/match_facts.dart';
import 'package:qfl/features/matches/widgets/match_header.dart';
import 'package:qfl/features/matches/widgets/match_lineups.dart';
import 'package:qfl/features/matches/widgets/match_summary.dart';
import 'package:qfl/features/matches/widgets/match_timeline.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Матч: таймлайн, составы и факты (§2.1).
///
/// Роут адресуемый: сюда приходят из списка тура, а на неделе 7 придёт
/// диплинк из пуша о голе.
class MatchScreen extends ConsumerStatefulWidget {
  /// Создаёт экран матча.
  const MatchScreen({required this.matchId, super.key});

  /// Идентификатор матча из адреса.
  final int matchId;

  @override
  ConsumerState<MatchScreen> createState() => _MatchScreenState();
}

class _MatchScreenState extends ConsumerState<MatchScreen> {
  int get matchId => widget.matchId;

  @override
  void initState() {
    super.initState();
    // `matchProvider` живёт, пока жив процесс (keep-alive), и при повторном
    // входе отдавал бы состояние прошлого открытия: без составов, объявленных
    // после него. Как обновиться, решает загрузка (`MatchController.reopen`).
    // Если провайдера ещё нет, первый `watch` сам загрузит данные: второй
    // запрос был бы лишним.
    if (ref.exists(matchProvider(matchId))) {
      unawaited(
        Future.microtask(() {
          if (mounted) ref.read(matchProvider(matchId).notifier).reopen();
        }),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final match = ref.watch(matchProvider(matchId));

    // Пока матч идёт, провайдер перечитывает его раз в 30 секунд. Подписка
    // живёт здесь: без подписчика Riverpod уничтожает провайдер, и опрос
    // прекращается сам, когда экран закрыт.
    ref.watch(liveMatchProvider(matchId));

    return Scaffold(
      appBar: AppBar(
        title: Text(
          switch (match) {
            // В заголовке тур, а не «клуб — клуб»: названия команд уже стоят
            // в шапке под ним, а склейка двух имён в строку — это текст мимо
            // ARB, который к тому же не помещается в заголовок на телефоне.
            AsyncData(:final value) => l10n.roundLabel(value.value.round),
            _ => l10n.matchTitle,
          },
        ),
      ),
      body: switch (match) {
        // Перезагрузка по `invalidate` (`MatchController.reopen`) держит
        // прежнее значение, но показывать его нельзя: ради того, чтобы не
        // выдать составы часовой давности за свежие, загрузка и перезапущена.
        AsyncData(:final value) when !match.isRefreshing => _Match(
          matchId: matchId,
          match: value,
        ),
        AsyncError(:final error) => LoadFailureView(
          error: error,
          onRetry: () => ref.invalidate(matchProvider(matchId)),
        ),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }
}

class _Match extends ConsumerWidget {
  const _Match({required this.matchId, required this.match});

  final int matchId;
  final Cached<MatchDetail> match;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final detail = match.value;
    final events = matchTimeline(detail);
    final homeLineup = lineupFor(detail, MatchSide.home);
    final awayLineup = lineupFor(detail, MatchSide.away);

    return Column(
      children: [
        if (match.isStale) DataAgeBanner(fetchedAt: match.fetchedAt),
        Expanded(
          child: RefreshIndicator(
            onRefresh: ref.read(matchProvider(matchId).notifier).refresh,
            child: ListView(
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                MatchHeader(match: detail),
                MatchFacts(match: detail, isOffline: match.isStale),
                const Divider(height: AppSpacing.xl),
                // Сводка считается по событиям, поэтому у матча без событий её
                // и нет: четыре нуля в ряд — это не «базовая статистика», а
                // шум на месте, где ещё нечего показывать.
                if (events.isNotEmpty) ...[
                  _SectionTitle(title: l10n.matchSectionSummary),
                  MatchSummary(match: detail),
                  const Divider(height: AppSpacing.xl),
                ],
                _SectionTitle(title: l10n.matchSectionTimeline),
                if (events.isEmpty)
                  StatusView(
                    icon: Icons.timeline_outlined,
                    title: l10n.timelineEmptyTitle,
                    body: detail.isLive
                        ? l10n.timelineEmptyLiveBody
                        : l10n.timelineEmptyBody,
                  )
                else
                  MatchTimeline(events: events),
                const Divider(height: AppSpacing.xl),
                _SectionTitle(title: l10n.matchSectionLineups),
                if (homeLineup.isEmpty && awayLineup.isEmpty)
                  StatusView(
                    icon: Icons.groups_outlined,
                    title: l10n.lineupsEmptyTitle,
                    body: l10n.lineupsEmptyBody,
                  )
                else ...[
                  MatchLineup(team: detail.homeTeam, lineup: homeLineup),
                  const Divider(height: AppSpacing.xl),
                  MatchLineup(team: detail.awayTeam, lineup: awayLineup),
                ],
                const SizedBox(height: AppSpacing.xl),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle({required this.title});

  final String title;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.fromLTRB(
      AppSpacing.lg,
      AppSpacing.sm,
      AppSpacing.lg,
      AppSpacing.sm,
    ),
    child: Text(title, style: Theme.of(context).textTheme.titleMedium),
  );
}
