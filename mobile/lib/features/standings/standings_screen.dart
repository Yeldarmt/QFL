import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/catalog/widgets/team_list.dart';
import 'package:qfl/features/standings/standings_providers.dart';
import 'package:qfl/features/standings/widgets/standings_table.dart';
import 'package:qfl/features/standings/widgets/zone_legend.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Что показывает экран: места или алфавитный список клубов.
enum _StandingsMode { table, clubs }

/// Турнирная таблица (§2.2) и список клубов (§2.3).
///
/// Два режима на одном экране, а не два таба: §8 фиксирует пять пунктов нижней
/// навигации, и клубам там места нет — а роут без входа в навигации был бы
/// экраном, до которого нельзя дойти.
class StandingsScreen extends StatefulWidget {
  /// Создаёт экран таблицы.
  const StandingsScreen({super.key});

  @override
  State<StandingsScreen> createState() => _StandingsScreenState();
}

class _StandingsScreenState extends State<StandingsScreen> {
  _StandingsMode _mode = _StandingsMode.table;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.navStandings)),
      // Заголовок — как у «Матчей» и «Лиг», переключатель режима — первой
      // строкой тела, а не в `AppBar.bottom`: у `bottom` высота фиксирована, и
      // при крупном шрифте кнопка залезала на заголовок. Первый сегмент зовётся
      // «Турнир», а не «Таблица»: иначе «Таблица» стояла бы трижды — подпись
      // таба, заголовок и сегмент.
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg,
              0,
              AppSpacing.lg,
              AppSpacing.sm,
            ),
            child: SizedBox(
              width: double.infinity,
              child: SegmentedButton<_StandingsMode>(
                segments: [
                  ButtonSegment(
                    value: _StandingsMode.table,
                    label: Text(l10n.standingsSegmentTable),
                  ),
                  ButtonSegment(
                    value: _StandingsMode.clubs,
                    label: Text(l10n.standingsSegmentClubs),
                  ),
                ],
                selected: {_mode},
                onSelectionChanged: (selection) =>
                    setState(() => _mode = selection.first),
              ),
            ),
          ),
          Expanded(
            child: switch (_mode) {
              _StandingsMode.table => const _Standings(),
              _StandingsMode.clubs => const _Clubs(),
            },
          ),
        ],
      ),
    );
  }
}

/// Алфавитный список клубов (§2.3).
class _Clubs extends ConsumerWidget {
  const _Clubs();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final teams = ref.watch(teamsProvider);

    return switch (teams) {
      AsyncData(:final value) => Column(
        children: [
          if (value.isStale) DataAgeBanner(fetchedAt: value.fetchedAt),
          Expanded(
            child: RefreshIndicator(
              onRefresh: ref.read(teamsProvider.notifier).refresh,
              child: value.value.isEmpty
                  ? ScrollableStatus(
                      child: StatusView(
                        icon: Icons.shield_outlined,
                        title: l10n.teamsEmptyTitle,
                        body: l10n.teamsEmptyBody,
                      ),
                    )
                  : TeamList(teams: value.value),
            ),
          ),
        ],
      ),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(teamsProvider),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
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
                    footer: ZoneLegend(zones: zones),
                  ),
          ),
        ),
      ],
    );
  }
}
