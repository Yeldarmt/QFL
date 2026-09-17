import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/fact_row.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/player_avatar.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/catalog/widgets/season_stats_table.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Карточка игрока: профиль и статистика сезона (§2.3).
class PlayerScreen extends ConsumerWidget {
  /// Создаёт экран игрока.
  const PlayerScreen({required this.playerId, super.key});

  /// Идентификатор игрока из адреса.
  final int playerId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final player = ref.watch(playerProvider(playerId));

    return Scaffold(
      appBar: AppBar(
        title: Text(
          switch (player) {
            AsyncData(:final value) => value.value.name,
            _ => AppL10n.of(context).playerTitle,
          },
        ),
      ),
      body: switch (player) {
        AsyncData(:final value) => _Player(playerId: playerId, player: value),
        AsyncError(:final error) => LoadFailureView(
            error: error,
            onRetry: () => ref.invalidate(playerProvider(playerId)),
          ),
        _ => const Center(child: CircularProgressIndicator()),
      },
    );
  }
}

class _Player extends ConsumerWidget {
  const _Player({required this.playerId, required this.player});

  final int playerId;
  final Cached<PlayerWithSeasonStats> player;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final profile = player.value;

    return Column(
      children: [
        if (player.isStale) DataAgeBanner(fetchedAt: player.fetchedAt),
        Expanded(
          child: RefreshIndicator(
            onRefresh: ref.read(playerProvider(playerId).notifier).refresh,
            child: ListView(
              // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
              // `RefreshIndicator` не срабатывает, когда содержимое короче
              // экрана и прокручивать нечего.
              physics: const AlwaysScrollableScrollPhysics(),
              children: [
                _Profile(player: profile),
                const Divider(height: AppSpacing.xl),
                _SeasonStats(player: profile),
              ],
            ),
          ),
        ),
      ],
    );
  }
}

/// Профиль: клуб, номер, амплуа и гражданство.
///
/// Даты рождения, роста и веса здесь нет: источник не отдаёт их ни у одного
/// из 454 игроков (проверено на живом ответе 2026-08-29), и пустые строки с
/// прочерками читались бы как сбой приложения.
///
/// Казахского имени у игроков источник не даёт вовсе, поэтому в казахском
/// интерфейсе `name` приходит русской формой — это решение заказчика от
/// 2026-08-29, а не потерянные данные: как только `name_kk` заполнят в
/// админке, приложение подхватит его без релиза.
class _Profile extends StatelessWidget {
  const _Profile({required this.player});

  final PlayerWithSeasonStats player;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final team = player.team;
    final number = player.jerseyNumber;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Фото — над строками профиля и по центру: на этом экране оно сам
        // предмет, а не знак при строке. Имя не подписывается — оно уже стоит
        // в заголовке экрана.
        Padding(
          padding: const EdgeInsets.symmetric(vertical: AppSpacing.lg),
          child: Center(
            child: PlayerAvatar(
              // Крупный вариант, а не строчный: `photo_url_avatar` в 96
              // пикселях был бы растянут вдвое из своего размера.
              photoUrl: player.photoUrlLarge,
              size: AppSizes.playerPhotoLarge,
            ),
          ),
        ),
        ListTile(
          leading: ClubLogo(
            name: team.name,
            logoUrl: team.logoUrl,
            colorHex: team.primaryColor,
          ),
          title: Text(team.name),
          onTap: () => context.push(AppRoutes.team(team.id)),
        ),
        FactRow(
          label: l10n.playerPosition,
          value: player.position.label(l10n),
        ),
        if (number != null)
          FactRow(label: l10n.playerJerseyNumber, value: '$number'),
        if (player.countryName.isNotEmpty)
          FactRow(
            label: l10n.playerCitizenship,
            value: player.countryName,
            // Легионерство — фактор при выборе игрока в фэнтези (§3.3),
            // поэтому оно стоит рядом с гражданством, а не отдельной строкой:
            // это одно и то же знание, названное двумя способами.
            badge: player.isLegionnaire ? l10n.playerLegionnaire : null,
          ),
        if (player.countryName.isEmpty && player.isLegionnaire)
          FactRow(
            label: l10n.playerCitizenship,
            value: l10n.valueMissing,
            badge: l10n.playerLegionnaire,
          ),
      ],
    );
  }
}

class _SeasonStats extends StatelessWidget {
  const _SeasonStats({required this.player});

  final PlayerWithSeasonStats player;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final seasons = player.seasonStats;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
          child: Text(
            l10n.playerSeasonStatsTitle,
            style: theme.textTheme.titleMedium,
          ),
        ),
        const SizedBox(height: AppSpacing.sm),
        if (seasons.isEmpty)
          Padding(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: StatusView(
              icon: Icons.query_stats_outlined,
              title: l10n.playerNoStatsTitle,
              body: l10n.playerNoStatsBody,
            ),
          )
        else
          // Свежий сезон первым — порядок задаёт бэкенд выборкой, клиент его
          // не пересортировывает.
          SeasonStatsTable(
            stats: seasons.first,
            position: player.position,
          ),
      ],
    );
  }
}
