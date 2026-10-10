import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/features/matches/data/player_short_name.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Составы двух команд в матче: две колонки, линии общими строками (§2.1).
///
/// Хозяева слева, гости справа; название, схема и тренер — в шапке колонки.
/// Вратари, защита, полузащита, нападение и запасные идут общими строками, и
/// высота строки — по большей из двух клеток: игрок против игрока стоят на
/// одной горизонтали, а не в двух независимо вытянутых списках.
///
/// Поле со схемой не рисуется, и это решение kickoff этапа 7 по факту данных:
/// линию игрока источник не отдаёт — `field_position` принимает только
/// `C`, `L`, `R`, `LC`, `RC`, и для схемы «4-2-3-1» расстановка полузащитников
/// по двум линиям была бы догадкой. Схема показывается так, как пришла:
/// строкой.
class MatchLineups extends StatelessWidget {
  /// Создаёт составы обеих команд.
  const MatchLineups({
    required this.homeTeam,
    required this.awayTeam,
    required this.home,
    required this.away,
    super.key,
  });

  /// Хозяева матча.
  final TeamShort homeTeam;

  /// Гости матча.
  final TeamShort awayTeam;

  /// Состав хозяев.
  final TeamLineup home;

  /// Состав гостей.
  final TeamLineup away;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final homeStarters = {
      for (final (position, list) in home.starters) position: list,
    };
    final awayStarters = {
      for (final (position, list) in away.starters) position: list,
    };
    // Линии идут от ворот к атаке, как их отдаёт бэкенд, а общий порядок
    // собирается по обеим командам: у одной из них линии может не быть вовсе.
    final positions = {
      for (final (position, _) in home.starters) position,
      for (final (position, _) in away.starters) position,
    }.toList()..sort((a, b) => a.index.compareTo(b.index));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        _Pair(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg,
            AppSpacing.lg,
            AppSpacing.lg,
            AppSpacing.sm,
          ),
          left: _TeamHeader(team: homeTeam, lineup: home),
          right: _TeamHeader(team: awayTeam, lineup: away, isEnd: true),
        ),
        _GroupTitle(title: l10n.lineupStarters),
        for (final position in positions) ...[
          _GroupTitle(title: position.label(l10n), isSubtitle: true),
          ..._rows(
            homeStarters[position] ?? const [],
            awayStarters[position] ?? const [],
          ),
        ],
        if (home.substitutes.isNotEmpty || away.substitutes.isNotEmpty) ...[
          _GroupTitle(title: l10n.lineupSubstitutes),
          ..._rows(home.substitutes, away.substitutes),
        ],
      ],
    );
  }

  /// Строки линии: i-й игрок хозяев напротив i-го игрока гостей.
  List<Widget> _rows(List<LineupEntry> left, List<LineupEntry> right) => [
    for (var i = 0; i < math.max(left.length, right.length); i++)
      _Pair(
        left: i < left.length ? _LineupCell(entry: left[i]) : null,
        right: i < right.length
            ? _LineupCell(entry: right[i], isEnd: true)
            : null,
      ),
  ];
}

/// Строка из двух равных колонок; высота — по большей клетке.
///
/// `IntrinsicHeight` здесь оправдан: строк два десятка на матч, а клетки
/// меняют высоту от кегля системы и подписи капитана — выровнять их иначе
/// можно только заранее заданной высотой, и та ломается на крупном шрифте.
class _Pair extends StatelessWidget {
  const _Pair({this.left, this.right, this.padding = EdgeInsets.zero});

  final Widget? left;
  final Widget? right;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) => Padding(
    padding: padding,
    child: IntrinsicHeight(
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Expanded(child: left ?? const SizedBox.shrink()),
          Expanded(child: right ?? const SizedBox.shrink()),
        ],
      ),
    ),
  );
}

/// Шапка колонки: название команды, схема и тренер.
class _TeamHeader extends StatelessWidget {
  const _TeamHeader({
    required this.team,
    required this.lineup,
    this.isEnd = false,
  });

  final TeamShort team;
  final TeamLineup lineup;

  /// Шапка гостей: текст прижат к правому краю колонки.
  final bool isEnd;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final align = isEnd ? CrossAxisAlignment.end : CrossAxisAlignment.start;
    final textAlign = isEnd ? TextAlign.end : TextAlign.start;
    final formation = lineup.formation;
    final coach = lineup.coach;

    Widget fact(String label, String value) => Padding(
      padding: const EdgeInsets.only(top: AppSpacing.xs),
      child: Column(
        crossAxisAlignment: align,
        children: [
          Text(
            label,
            textAlign: textAlign,
            style: theme.textTheme.labelSmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          Text(value, textAlign: textAlign, style: theme.textTheme.bodyMedium),
        ],
      ),
    );

    return Padding(
      padding: isEnd
          ? const EdgeInsets.only(left: AppSpacing.sm)
          : const EdgeInsets.only(right: AppSpacing.sm),
      child: Column(
        crossAxisAlignment: align,
        children: [
          Text(
            team.name,
            textAlign: textAlign,
            style: theme.textTheme.titleMedium,
          ),
          if (formation != null && formation.isNotEmpty)
            fact(l10n.lineupFormation, formation),
          if (coach != null && coach.isNotEmpty) fact(l10n.lineupCoach, coach),
        ],
      ),
    );
  }
}

class _GroupTitle extends StatelessWidget {
  const _GroupTitle({required this.title, this.isSubtitle = false});

  final String title;
  final bool isSubtitle;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: EdgeInsets.fromLTRB(
        AppSpacing.lg,
        isSubtitle ? AppSpacing.md : AppSpacing.lg,
        AppSpacing.lg,
        AppSpacing.xs,
      ),
      child: Text(
        title,
        style: isSubtitle
            ? theme.textTheme.labelMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              )
            : theme.textTheme.titleSmall,
      ),
    );
  }
}

/// Клетка состава: номер, фамилия в одну строку, повязка и стрелки замен.
///
/// Фамилия ужимается (`FittedBox.scaleDown`), а не переносится по буквам — как
/// на поле состава (решение 3a): в половине экрана длинная фамилия иначе
/// ломалась бы посреди слова. Капитан и замены — второй строкой под ней, где
/// им хватает места при любом кегле.
class _LineupCell extends StatelessWidget {
  const _LineupCell({required this.entry, this.isEnd = false});

  final LineupEntry entry;

  /// Клетка гостей: зеркальна целиком, как во Flashscore, — номер у правого
  /// края колонки, имя, «Капитан» и метки замен выровнены вправо.
  final bool isEnd;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final player = entry.player;
    final isCaptain = entry.slot.isCaptain ?? false;
    final hasMarks = entry.cameOnAt != null || entry.cameOffAt != null;
    final number = SizedBox(
      width: AppSpacing.xl,
      child: Text(
        '${entry.slot.jerseyNumber}',
        textAlign: isEnd ? TextAlign.end : TextAlign.center,
        style: theme.textTheme.titleSmall?.copyWith(
          color: theme.colorScheme.primary,
        ),
      ),
    );

    return InkWell(
      onTap: player == null
          ? null
          : () => context.push(AppRoutes.player(player.id)),
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.sm,
        ),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            // Номер занимает фиксированную ширину, иначе имена не выстраиваются
            // в колонку: у одного игрока номер 7, у другого 77.
            if (!isEnd) number,
            if (!isEnd) const SizedBox(width: AppSpacing.sm),
            Expanded(
              child: Column(
                crossAxisAlignment: isEnd
                    ? CrossAxisAlignment.end
                    : CrossAxisAlignment.start,
                children: [
                  FittedBox(
                    fit: BoxFit.scaleDown,
                    alignment: isEnd
                        ? AlignmentDirectional.centerEnd
                        : AlignmentDirectional.centerStart,
                    child: Text(
                      player == null
                          ? l10n.valueMissing
                          : playerShortName(player),
                      maxLines: 1,
                      softWrap: false,
                      style: theme.textTheme.bodyMedium,
                    ),
                  ),
                  if (isCaptain)
                    Text(l10n.lineupCaptain, style: theme.textTheme.labelSmall),
                  // Замены показаны в составе, а не только в таймлайне (§2.1):
                  // иначе, чтобы понять, кто из заявки вышел на поле, пришлось
                  // бы вычитывать всю ленту событий.
                  if (hasMarks) _SubstitutionMarks(entry: entry, isEnd: isEnd),
                ],
              ),
            ),
            if (isEnd) const SizedBox(width: AppSpacing.sm),
            if (isEnd) number,
          ],
        ),
      ),
    );
  }
}

class _SubstitutionMarks extends StatelessWidget {
  const _SubstitutionMarks({required this.entry, required this.isEnd});

  final LineupEntry entry;

  /// Гости: метки идут справа налево, к центру экрана.
  final bool isEnd;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final cameOn = entry.cameOnAt;
    final cameOff = entry.cameOffAt;
    if (cameOn == null && cameOff == null) return const SizedBox.shrink();

    final theme = Theme.of(context);

    // Порядок меток не зеркалится: экранный чтец идёт по геометрии, и у гостей
    // «вышел» читался бы раньше «вошёл». Колонка гостей прижимает их вправо
    // выравниванием, а не обратным порядком.
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        if (cameOn != null)
          _Mark(
            icon: Icons.arrow_downward,
            minute: cameOn,
            label: l10n.substitutionIn,
            color: theme.colorScheme.primary,
            isEnd: isEnd,
          ),
        if (cameOff != null)
          _Mark(
            icon: Icons.arrow_upward,
            minute: cameOff,
            label: l10n.substitutionOut,
            color: theme.colorScheme.onSurfaceVariant,
            isEnd: isEnd,
          ),
      ],
    );
  }
}

class _Mark extends StatelessWidget {
  const _Mark({
    required this.icon,
    required this.minute,
    required this.label,
    required this.color,
    required this.isEnd,
  });

  final IconData icon;
  final int minute;
  final String label;
  final Color color;
  final bool isEnd;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Padding(
      padding: isEnd
          ? const EdgeInsetsDirectional.only(end: AppSpacing.sm)
          : const EdgeInsetsDirectional.only(start: AppSpacing.sm),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: AppSpacing.md, semanticLabel: label, color: color),
          Text(
            l10n.matchMinute(minute),
            style: theme.textTheme.labelSmall?.copyWith(color: color),
          ),
        ],
      ),
    );
  }
}
