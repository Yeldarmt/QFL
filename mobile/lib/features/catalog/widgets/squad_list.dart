import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/positions.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/player_avatar.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Состав клуба, сгруппированный по амплуа (§2.3).
class SquadList extends StatelessWidget {
  /// Создаёт список состава.
  const SquadList({required this.players, super.key});

  /// Игроки клуба в порядке, заданном бэкендом.
  final List<Player> players;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final groups = groupByPosition(players, (player) => player.position);

    return ListView.builder(
      // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
      // `RefreshIndicator` не срабатывает, когда содержимое короче
      // экрана и прокручивать нечего.
      physics: const AlwaysScrollableScrollPhysics(),
      itemCount: groups.length,
      itemBuilder: (context, index) {
        final (position, group) = groups[index];
        return _PositionGroup(
          title: position.label(l10n),
          players: group,
        );
      },
    );
  }
}

class _PositionGroup extends StatelessWidget {
  const _PositionGroup({required this.title, required this.players});

  final String title;
  final List<Player> players;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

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
          child: Text(title, style: theme.textTheme.titleSmall),
        ),
        for (final player in players) _SquadRow(player: player),
      ],
    );
  }
}

class _SquadRow extends StatelessWidget {
  const _SquadRow({required this.player});

  final Player player;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final number = player.jerseyNumber;

    return ListTile(
      // Лицо в знаке строки, номер — справа (решение 2 kickoff этапа 3).
      // Имена по-прежнему выстраиваются в колонку: их держит постоянная
      // сторона круга, как раньше держала фиксированная ширина под номером.
      leading: PlayerAvatar(photoUrl: player.photoUrlAvatar),
      title: Text(player.name),
      trailing: Row(
        mainAxisSize: MainAxisSize.min,
        spacing: AppSpacing.sm,
        children: [
          // Признак легионера стоит в списке, а не только в карточке: §3.3
          // делает лимит на легионеров фактором при выборе, и ради него не
          // должно приходиться открывать каждого игрока.
          if (player.isLegionnaire)
            Icon(
              Icons.flight_takeoff,
              size: AppSpacing.lg,
              // Значок один, и без подписи он ничего не сообщает скринридеру.
              semanticLabel: l10n.playerLegionnaire,
              color: theme.colorScheme.onSurfaceVariant,
            ),
          // Номер последним: он у всех, а значок легионера — нет, и в обратном
          // порядке колонка номеров ездила бы по строкам.
          Text(
            number == null ? l10n.valueMissing : '$number',
            style: theme.textTheme.titleMedium
                ?.copyWith(color: theme.colorScheme.primary),
          ),
        ],
      ),
      onTap: () => context.push(AppRoutes.player(player.id)),
    );
  }
}
