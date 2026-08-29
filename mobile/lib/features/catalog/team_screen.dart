import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/catalog/widgets/club_logo.dart';
import 'package:qfl/features/catalog/widgets/fact_row.dart';
import 'package:qfl/features/catalog/widgets/squad_list.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Клуб: карточка и состав (§2.3).
///
/// Роут адресуемый: сюда приходят из таблицы, из списка клубов, а на неделе 7
/// придёт диплинк из пуша.
class TeamScreen extends ConsumerWidget {
  /// Создаёт экран клуба.
  const TeamScreen({required this.teamId, super.key});

  /// Идентификатор клуба из адреса.
  final int teamId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final team = ref.watch(teamProvider(teamId));

    return Scaffold(
      appBar: AppBar(
        title: Text(
          switch (team) {
            AsyncData(:final value) => value.value.name,
            _ => AppL10n.of(context).teamTitle,
          },
        ),
      ),
      body: switch (team) {
        AsyncData(:final value) => _Team(teamId: teamId, team: value),
        AsyncError(:final error) => LoadFailureView(
            error: error,
            onRetry: () => ref.invalidate(teamProvider(teamId)),
          ),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }
}

class _Team extends ConsumerWidget {
  const _Team({required this.teamId, required this.team});

  final int teamId;
  final Cached<Team> team;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final squad = ref.watch(squadProvider(teamId));

    return Column(
      children: [
        if (team.isStale) DataAgeBanner(fetchedAt: team.fetchedAt),
        _TeamHeader(team: team.value),
        Expanded(
          child: RefreshIndicator(
            onRefresh: () async {
              await ref.read(teamProvider(teamId).notifier).refresh();
              await ref.read(squadProvider(teamId).notifier).refresh();
            },
            child: switch (squad) {
              AsyncData(:final value) => _Squad(players: value.value),
              AsyncError(:final error) => ScrollableStatus(
                  child: LoadFailureView(
                    error: error,
                    onRetry: () => ref.invalidate(squadProvider(teamId)),
                  ),
                ),
              _ => const Center(child: CircularProgressIndicator()),
            },
          ),
        ),
      ],
    );
  }
}

class _Squad extends StatelessWidget {
  const _Squad({required this.players});

  final List<Player> players;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return players.isEmpty
        ? ScrollableStatus(
            child: StatusView(
              icon: Icons.groups_outlined,
              title: l10n.squadEmptyTitle,
              body: l10n.squadEmptyBody,
            ),
          )
        : SquadList(players: players);
  }
}

/// Шапка клуба: логотип, название и факты о клубе (§2.3).
///
/// Стадиона и фирменных цветов здесь нет, и это не упущение: источник не
/// отдаёт их в карточке клуба — `stadium` пуст у всех шестнадцати клубов, как
/// и `primary_color` (проверено на живом ответе 2026-08-29). Пустые блоки не
/// рисуются вовсе: прочерк на месте города читается как сбой приложения,
/// хотя данных просто нет.
class _TeamHeader extends StatelessWidget {
  const _TeamHeader({required this.team});

  final Team team;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Row(
            children: [
              ClubLogo(
                name: team.name,
                logoUrl: team.logoUrl,
                colorHex: team.primaryColor,
                size: AppSpacing.xxl * 2,
              ),
              const SizedBox(width: AppSpacing.lg),
              Expanded(
                child: Text(team.name, style: theme.textTheme.titleLarge),
              ),
            ],
          ),
        ),
        // Факты идут строками во всю ширину, как в карточке игрока: подпись
        // слева, значение справа. В колонке рядом с логотипом та же строка
        // сжималась бы до неузнаваемости на телефоне.
        if (team.city.isNotEmpty)
          FactRow(label: l10n.teamCity, value: team.city),
        if (team.foundedYear != null)
          FactRow(label: l10n.teamFounded, value: '${team.foundedYear}'),
      ],
    );
  }
}
