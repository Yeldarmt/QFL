import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/place_change.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Ширина колонки места и колонок с очками.
const _placeWidth = 40.0;
const _pointsWidth = 56.0;

/// Таблица лиги: место, изменение места за тур, очки за тур, всего (§4.4).
///
/// Не `StandingsTable`, хотя тот и был образцом: та таблица про клубы — восемь
/// показателей, зоны еврокубков и прокрутка колонок вбок (§2.2). Здесь четыре
/// колонки и они помещаются на телефон целиком, а строка — команда человека, а
/// не клуб: ни логотипа, ни зоны у неё нет.
class LeagueStandingsTable extends StatelessWidget {
  /// Создаёт таблицу лиги.
  const LeagueStandingsTable({
    required this.rows,
    required this.controller,
    required this.onTeamTap,
    this.footer,
    super.key,
  });

  /// Строки в порядке сервера — от первого места к последнему.
  final List<LeagueStanding> rows;

  /// Контроллер прокрутки: по нему экран догружает следующую страницу.
  final ScrollController controller;

  /// Открыть расшифровку очков команды.
  final ValueChanged<int> onTeamTap;

  /// Что показать под последней строкой — индикатор догрузки.
  final Widget? footer;

  @override
  Widget build(BuildContext context) {
    final footer = this.footer;

    return ListView.separated(
      // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
      // `RefreshIndicator` не срабатывает, когда содержимое короче
      // экрана и прокручивать нечего.
      physics: const AlwaysScrollableScrollPhysics(),
      controller: controller,
      itemCount: rows.length + (footer == null ? 1 : 2),
      separatorBuilder: (context, index) => const Divider(height: 1),
      itemBuilder: (context, index) => switch (index) {
        0 => const _Header(),
        _ when index <= rows.length => _Row(
          row: rows[index - 1],
          onTap: () => onTeamTap(rows[index - 1].team.id),
        ),
        _ => footer ?? const SizedBox.shrink(),
      },
    );
  }
}

class _Header extends StatelessWidget {
  const _Header();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final style = theme.textTheme.labelSmall?.copyWith(
      color: theme.colorScheme.onSurfaceVariant,
    );

    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        children: [
          SizedBox(
            width: _placeWidth,
            child: Text(l10n.leagueColumnPlace, style: style),
          ),
          Expanded(child: Text(l10n.leagueColumnTeam, style: style)),
          SizedBox(
            width: _pointsWidth,
            child: Text(
              l10n.leagueColumnRound,
              style: style,
              textAlign: TextAlign.end,
            ),
          ),
          SizedBox(
            width: _pointsWidth,
            child: Text(
              l10n.leagueColumnTotal,
              style: style,
              textAlign: TextAlign.end,
            ),
          ),
        ],
      ),
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({required this.row, required this.onTap});

  final LeagueStanding row;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.md,
        ),
        child: Row(
          children: [
            SizedBox(
              width: _placeWidth,
              child: Row(
                children: [
                  Text('${row.place}', style: theme.textTheme.bodyMedium),
                  PlaceChange(change: row.placeChange),
                ],
              ),
            ),
            Expanded(
              child: Text(
                row.team.name,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: theme.textTheme.bodyMedium,
              ),
            ),
            SizedBox(
              width: _pointsWidth,
              child: Text(
                '${row.roundPoints}',
                textAlign: TextAlign.end,
                style: theme.textTheme.bodyMedium,
              ),
            ),
            SizedBox(
              width: _pointsWidth,
              child: Text(
                '${row.total}',
                textAlign: TextAlign.end,
                style: theme.textTheme.titleSmall,
              ),
            ),
          ],
        ),
      ),
    );
  }
}
