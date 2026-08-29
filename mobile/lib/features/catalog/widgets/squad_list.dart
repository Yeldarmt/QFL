import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Порядок амплуа в составе — футбольный, от ворот к атаке (§2.3).
///
/// Бэкенд сортирует состав по коду амплуа, то есть по алфавиту: DEF, FWD, GK,
/// MID. Читать состав в таком порядке невозможно, поэтому группировка — здесь;
/// менять сортировку на бэкенде значило бы зашить в контракт представление
/// одного экрана.
const List<PositionEnum> _positionOrder = [
  PositionEnum.gk,
  PositionEnum.def,
  PositionEnum.mid,
  PositionEnum.fwd,
];

/// Состав клуба, сгруппированный по амплуа (§2.3).
class SquadList extends StatelessWidget {
  /// Создаёт список состава.
  const SquadList({required this.players, super.key});

  /// Игроки клуба в порядке, заданном бэкендом.
  final List<Player> players;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final groups = _groupByPosition(players);

    return ListView.builder(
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

  /// Группы в порядке [_positionOrder]; пустые амплуа заголовка не получают.
  ///
  /// Незнакомое клиенту амплуа не теряется: генератор сводит его к `$unknown`,
  /// и такая группа встаёт в конец с общей подписью — молча спрятать игрока
  /// хуже, чем показать его под непонятным заголовком.
  static List<(PositionEnum, List<Player>)> _groupByPosition(
    List<Player> players,
  ) {
    final byPosition = <PositionEnum, List<Player>>{};
    for (final player in players) {
      byPosition.putIfAbsent(player.position, () => []).add(player);
    }

    final known = _positionOrder
        .where(byPosition.containsKey)
        .map((position) => (position, byPosition.remove(position)!));
    final rest = byPosition.entries.map((entry) => (entry.key, entry.value));
    return [...known, ...rest];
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
      // Номер занимает фиксированную ширину, иначе имена в списке не
      // выстраиваются в колонку: у одного игрока номер 7, у другого 77.
      leading: SizedBox(
        width: AppSpacing.xxl,
        child: Text(
          number == null ? l10n.valueMissing : '$number',
          textAlign: TextAlign.center,
          style: theme.textTheme.titleMedium
              ?.copyWith(color: theme.colorScheme.primary),
        ),
      ),
      title: Text(player.name),
      // Признак легионера стоит в списке, а не только в карточке: §3.3 делает
      // лимит на легионеров фактором при выборе, и ради него не должно
      // приходиться открывать каждого игрока.
      trailing: player.isLegionnaire
          ? Icon(
              Icons.flight_takeoff,
              size: AppSpacing.lg,
              // Значок один, и без подписи он ничего не сообщает скринридеру.
              semanticLabel: l10n.playerLegionnaire,
              color: theme.colorScheme.onSurfaceVariant,
            )
          : null,
      onTap: () => context.push(AppRoutes.player(player.id)),
    );
  }
}
