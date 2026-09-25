import 'package:flutter/material.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/features/fantasy/data/club_battle.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Ширина колонки места и колонки одного показателя.
const _placeWidth = 28.0;
const _statWidth = 32.0;

/// Таблица битвы за серию: место, сыграно, В/Н/П, очки (`PROPOSALS.md` §1).
///
/// Очки 3-1-0, как в настоящей таблице КПЛ, и подписи колонок берутся у неё же
/// (`standingsColumn*`): в таблице сезона они означают ровно то же самое, а
/// второй перевод слова «сыграно» разошёлся бы с первым.
///
/// Не `StandingsTable` и не `LeagueStandingsTable`, хотя обе были образцом.
/// От первой отличается тем, что помещается на телефон целиком и вбок не
/// прокручивается; от второй — строкой: здесь клуб с логотипом, а не команда
/// человека, и колонки турнирные, а не «тур/всего».
///
/// Суммы средних (`ClubBattleRow.averageTotal`) колонкой нет: это разряд
/// таблицы после очков, а шестой показатель на телефоне заставил бы всю
/// таблицу прокручиваться вбок ради числа, которое объясняет уже видимый
/// порядок строк.
class ClubBattleTable extends StatelessWidget {
  /// Создаёт таблицу серии.
  const ClubBattleTable({
    required this.rows,
    required this.myClub,
    required this.onClubTap,
    super.key,
  });

  /// Строки в порядке сервера — от первого места к последнему.
  final List<BattleStanding> rows;

  /// Клуб спрашивающего: его строка подсвечена. `null` — клуба нет.
  final int? myClub;

  /// Открыть клуб.
  final ValueChanged<int> onClubTap;

  @override
  Widget build(BuildContext context) => Column(
    children: [
      const _Header(),
      for (final row in rows) ...[
        // Разделитель между строками — как в таблице лиги: обе читаются
        // сверху вниз построчно.
        const Divider(height: 1),
        _Row(
          standing: row,
          isMine: row.club.id == myClub,
          onTap: () => onClubTap(row.club.id),
        ),
      ],
    ],
  );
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
          const SizedBox(width: _placeWidth),
          Expanded(child: Text(l10n.standingsColumnClub, style: style)),
          _Stat(value: l10n.standingsColumnPlayed, style: style),
          _Stat(value: l10n.standingsColumnWins, style: style),
          _Stat(value: l10n.standingsColumnDraws, style: style),
          _Stat(value: l10n.standingsColumnLosses, style: style),
          _Stat(value: l10n.standingsColumnPoints, style: style),
        ],
      ),
    );
  }
}

class _Row extends StatelessWidget {
  const _Row({
    required this.standing,
    required this.isMine,
    required this.onTap,
  });

  final BattleStanding standing;
  final bool isMine;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final row = standing.row;
    final locale = l10n.localeName;
    final style = isMine
        ? theme.textTheme.titleSmall
        : theme.textTheme.bodyMedium;

    return InkWell(
      onTap: onTap,
      // `Ink`, а не `Container`: непрозрачный контейнер закрывает чернильный
      // отклик, и подсвеченная строка — та самая, которую жмут чаще всего, —
      // нажималась бы без ряби, в отличие от соседних (находка ds-parity).
      child: Ink(
        // Своя строка подсвечена, а не помечена значком: таблица из шестнадцати
        // строк читается сверху вниз, и человек ищет в ней ровно одну.
        color: isMine ? theme.colorScheme.surfaceContainerHighest : null,
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.sm,
        ),
        child: Row(
          children: [
            SizedBox(
              width: _placeWidth,
              child: Text(
                plainPoints(row.place, locale),
                style: theme.textTheme.bodyMedium,
              ),
            ),
            Expanded(
              child: Row(
                children: [
                  ClubLogo(
                    name: standing.club.name,
                    logoUrl: standing.club.logoUrl,
                    colorHex: standing.club.primaryColor,
                    size: AppSizes.clubLogoTable,
                  ),
                  const SizedBox(width: AppSpacing.sm),
                  Expanded(
                    child: Text(
                      standing.club.shortName ?? standing.club.name,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                      style: style,
                    ),
                  ),
                ],
              ),
            ),
            _Stat(value: plainPoints(row.played, locale), style: style),
            _Stat(value: plainPoints(row.won, locale), style: style),
            _Stat(value: plainPoints(row.drawn, locale), style: style),
            _Stat(value: plainPoints(row.lost, locale), style: style),
            _Stat(
              value: plainPoints(row.points, locale),
              style: theme.textTheme.titleSmall,
            ),
          ],
        ),
      ),
    );
  }
}

/// Одна клетка показателя — шапки или строки.
class _Stat extends StatelessWidget {
  const _Stat({required this.value, required this.style});

  final String value;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) => SizedBox(
    width: _statWidth,
    child: Text(value, textAlign: TextAlign.end, style: style),
  );
}
