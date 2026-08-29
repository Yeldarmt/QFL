import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/matches/widgets/data_age_banner.dart';
import 'package:qfl/features/standings/standings_providers.dart';
import 'package:qfl/features/standings/widgets/standings_table.dart';
import 'package:qfl/features/standings/widgets/zone_legend.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Турнирная таблица (§2.2).
class StandingsScreen extends StatelessWidget {
  /// Создаёт экран таблицы.
  const StandingsScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).navStandings)),
        body: const _Standings(),
      );
}

class _Standings extends ConsumerWidget {
  const _Standings();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final standings = ref.watch(standingsProvider);

    return switch (standings) {
      AsyncData(:final value) => _Table(standings: value),
      AsyncError(:final error) => LoadFailureView(
          error: error,
          onRetry: () => ref.invalidate(standingsProvider),
        ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

class _Table extends ConsumerWidget {
  const _Table({required this.standings});

  final Cached<List<Standing>> standings;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final zones = ref.watch(standingZonesProvider);
    final rows = standings.value;

    return Column(
      children: [
        if (standings.isStale) DataAgeBanner(fetchedAt: standings.fetchedAt),
        Expanded(
          child: RefreshIndicator(
            onRefresh: ref.read(standingsProvider.notifier).refresh,
            child: rows.isEmpty
                ? ScrollableStatus(
                    child: StatusView(
                      icon: Icons.leaderboard_outlined,
                      title: l10n.standingsEmptyTitle,
                      body: l10n.standingsEmptyBody,
                    ),
                  )
                : StandingsTable(
                    rows: rows,
                    zones: zones,
                    onTeamTap: (teamId) => context.push(AppRoutes.team(teamId)),
                  ),
          ),
        ),
        ZoneLegend(zones: zones),
      ],
    );
  }
}
