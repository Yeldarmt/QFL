import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/place_change.dart';
import 'package:qfl/features/standings/data/standing_zones.dart';
import 'package:qfl/features/standings/widgets/form_badges.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Высота строки и шапки.
///
/// Заданы числом намеренно: таблица собрана из двух колонок — закреплённой и
/// прокручиваемой, — и строки в них совпадают построчно только при одинаковой
/// высоте. Синхронизировать две прокрутки было бы дороже и хрупче.
const _rowHeight = 48.0;
const _headerHeight = 36.0;

/// Ширина закреплённой части: полоска зоны, место, монограмма и название.
///
/// Подобрана по самому длинному названию сезона-2026 — «Алтай Өскемен»: на
/// 168 точках оно обрезалось многоточием (находка devtools-verify). Показатели
/// от этого не страдают, они и так прокручиваются вбок.
const _teamColumnWidth = 196.0;

/// Ширина колонки с числом и с формой последних матчей.
const _statColumnWidth = 36.0;
const _formColumnWidth = 116.0;

/// Ширина цветной полоски зоны.
const _zoneStripeWidth = 4.0;

/// Турнирная таблица (§2.2).
///
/// Все восемь показателей показываются целиком, а не прячутся: §2.2
/// перечисляет их поимённо. На телефон они не помещаются, поэтому колонки
/// прокручиваются вбок, а место и клуб остаются на виду (решение kickoff
/// этапа 5).
class StandingsTable extends StatelessWidget {
  /// Создаёт таблицу.
  const StandingsTable({
    required this.rows,
    required this.zones,
    required this.onTeamTap,
    this.footer,
    super.key,
  });

  /// Строки таблицы в порядке, который прислал бэкенд.
  final List<Standing> rows;

  /// Зоны с цветами и границами из `/config/`.
  final List<StandingZone> zones;

  /// Открыть клуб.
  final ValueChanged<int> onTeamTap;

  /// Блок под последней строкой — легенда зон.
  ///
  /// Едет в той же вертикальной прокрутке, а не закреплён под ней: закреплённая
  /// легенда читалась концом таблицы, и 16-я строка пряталась за ней.
  final Widget? footer;

  @override
  Widget build(BuildContext context) => SingleChildScrollView(
    // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
    // `RefreshIndicator` не срабатывает, когда содержимое короче
    // экрана и прокручивать нечего.
    physics: const AlwaysScrollableScrollPhysics(),
    child: Column(
      children: [
        Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _TeamColumn(rows: rows, zones: zones, onTeamTap: onTeamTap),
            Expanded(
              child: SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: _StatsColumns(rows: rows, onTeamTap: onTeamTap),
              ),
            ),
          ],
        ),
        ?footer,
      ],
    ),
  );
}

/// Закреплённая часть: место, монограмма и название клуба.
class _TeamColumn extends StatelessWidget {
  const _TeamColumn({
    required this.rows,
    required this.zones,
    required this.onTeamTap,
  });

  final List<Standing> rows;
  final List<StandingZone> zones;
  final ValueChanged<int> onTeamTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return SizedBox(
      width: _teamColumnWidth,
      child: Column(
        children: [
          _HeaderCell(
            width: _teamColumnWidth,
            alignment: Alignment.centerLeft,
            padding: AppSpacing.lg,
            label: l10n.standingsColumnClub,
          ),
          for (final row in rows)
            InkWell(
              onTap: () => onTeamTap(row.team.id),
              child: SizedBox(
                height: _rowHeight,
                child: Row(
                  children: [
                    Container(
                      width: _zoneStripeWidth,
                      height: _rowHeight,
                      color: parseHexColor(
                        zoneForPosition(zones, row.position)?.color,
                      ),
                    ),
                    SizedBox(
                      width: 28,
                      child: Text(
                        '${row.position}',
                        textAlign: TextAlign.center,
                        style: theme.textTheme.bodyMedium,
                      ),
                    ),
                    _PositionChange(change: row.positionChange),
                    ClubLogo(
                      name: row.team.name,
                      logoUrl: row.team.logoUrl,
                      colorHex: row.team.primaryColor,
                      size: AppSizes.clubLogoTable,
                    ),
                    const SizedBox(width: AppSpacing.sm),
                    Expanded(
                      child: Text(
                        row.team.name,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: theme.textTheme.titleSmall,
                      ),
                    ),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// Изменение места с прошлого тура — с шириной под колонку.
///
/// Знак рисует общий `PlaceChange` (§2.2 и §4.4 показывают его одинаково), а
/// ширина остаётся здесь: колонка места в этой таблице закреплена, и пустое
/// место обязано занимать столько же, сколько стрелка, — иначе строки с
/// изменением и без разъезжаются по горизонтали.
///
/// Показывается, только когда источник его прислал: в справочнике поле
/// заполняет парсер (`apps/providers/kff/parsers.py:339`), и на части данных
/// оно пустое — вечно пустая колонка со стрелками была бы шумом.
class _PositionChange extends StatelessWidget {
  const _PositionChange({required this.change});

  final int? change;

  @override
  Widget build(BuildContext context) {
    final change = this.change;
    if (change == null || change == 0) {
      return const SizedBox(width: AppSpacing.sm);
    }
    return SizedBox(
      width: AppSpacing.md,
      child: PlaceChange(change: change),
    );
  }
}

/// Прокручиваемая часть: показатели и форма.
class _StatsColumns extends StatelessWidget {
  const _StatsColumns({required this.rows, required this.onTeamTap});

  final List<Standing> rows;
  final ValueChanged<int> onTeamTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Column(
      children: [
        Row(
          children: [
            for (final label in [
              l10n.standingsColumnPlayed,
              l10n.standingsColumnWins,
              l10n.standingsColumnDraws,
              l10n.standingsColumnLosses,
              l10n.standingsColumnGoalsFor,
              l10n.standingsColumnGoalsAgainst,
              l10n.standingsColumnGoalDifference,
              l10n.standingsColumnPoints,
            ])
              _HeaderCell(width: _statColumnWidth, label: label),
            _HeaderCell(
              width: _formColumnWidth,
              label: l10n.standingsColumnForm,
              alignment: Alignment.centerLeft,
            ),
          ],
        ),
        for (final row in rows)
          // Показатели живут в отдельной от названия колонке, и скринридер
          // читает их как самостоятельную кнопку: без имени клуба это был бы
          // просто ряд чисел.
          Semantics(
            label: row.team.name,
            child: InkWell(
              onTap: () => onTeamTap(row.team.id),
              child: SizedBox(
                height: _rowHeight,
                child: Row(
                  children: [
                    for (final value in [
                      row.played,
                      row.wins,
                      row.draws,
                      row.losses,
                      row.goalsFor,
                      row.goalsAgainst,
                      row.goalDifference,
                    ])
                      _StatCell(value: value),
                    _StatCell(value: row.points, emphasized: true),
                    SizedBox(
                      width: _formColumnWidth,
                      child: FormBadges(form: row.form),
                    ),
                  ],
                ),
              ),
            ),
          ),
      ],
    );
  }
}

class _HeaderCell extends StatelessWidget {
  const _HeaderCell({
    required this.width,
    required this.label,
    this.alignment = Alignment.center,
    this.padding = 0,
  });

  final double width;
  final String label;
  final Alignment alignment;

  /// Отступ слева: заголовок «Клуб» не липнет к краю экрана.
  final double padding;

  @override
  Widget build(BuildContext context) => SizedBox(
    width: width,
    height: _headerHeight,
    child: Align(
      alignment: alignment,
      child: Padding(
        padding: EdgeInsetsDirectional.only(start: padding),
        child: Text(label, style: Theme.of(context).textTheme.labelSmall),
      ),
    ),
  );
}

class _StatCell extends StatelessWidget {
  const _StatCell({required this.value, this.emphasized = false});

  final int? value;
  final bool emphasized;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return SizedBox(
      width: _statColumnWidth,
      child: Text(
        // Пустое значение показывается прочерком, а не нулём: «ноль побед» и
        // «данных нет» — разные вещи, и путать их в таблице нельзя.
        value?.toString() ?? AppL10n.of(context).valueMissing,
        textAlign: TextAlign.center,
        style: emphasized
            ? theme.textTheme.titleSmall
            : theme.textTheme.bodyMedium,
      ),
    );
  }
}
