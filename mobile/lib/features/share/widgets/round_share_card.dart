import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/points_line.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/share/widgets/share_card.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Карточка итога тура для шеринга.
///
/// Слагаемые те же и в том же виде, что на экране расшифровки (`PointsLine`):
/// картинка, показывающая другой набор строк, начинала бы спор об очках вместо
/// того, чтобы его закрывать (§4.3).
class RoundShareCard extends StatelessWidget {
  /// Создаёт карточку итога [breakdown] команды [teamName].
  const RoundShareCard({
    required this.breakdown,
    required this.teamName,
    required this.emblemSymbol,
    required this.emblemColor,
    super.key,
  });

  /// Расшифровка тура — та же, по которой строится экран очков.
  final RoundBreakdown breakdown;

  /// Название команды.
  final String teamName;

  /// Символ эмблемы команды.
  final EmblemSymbolEnum emblemSymbol;

  /// Цвет эмблемы команды.
  final EmblemColorEnum emblemColor;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final locale = l10n.localeName;
    final round = breakdown.round;
    final chip = round.chip;
    final rank = round.rank;
    final captain = breakdown.captain;

    return ShareCard(
      round: round.round.round,
      teamName: teamName,
      emblemSymbol: emblemSymbol,
      emblemColor: emblemColor,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Итог — крупным числом, а не строкой в списке: ради него картинкой
          // и делятся, и в превью мессенджера читается только он.
          //
          // `displaySmall` — роль «счёт матча и прочие крупные числа»
          // (`app_typography.dart:43`). Соседний `displayMedium` типографикой
          // приложения не заполнен вовсе, и число уехало бы на дефолт Material
          // (45 px, обычное начертание) мимо всей шкалы.
          Text(
            plainPoints(round.total ?? 0, locale),
            textAlign: TextAlign.center,
            style: theme.textTheme.displaySmall?.copyWith(
              color: theme.colorScheme.primary,
            ),
          ),
          Text(
            l10n.pointsTotal,
            textAlign: TextAlign.center,
            style: theme.textTheme.bodyMedium?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          // Сыгранная фишка стоит у итога, а не в списке слагаемых: она его
          // объясняет («тройной капитан»), но сама очков не приносит и строкой
          // со значением выглядела бы слагаемым без числа.
          if (chip != null)
            Text(
              l10n.pointsChipPlayed(chip.label(l10n)),
              textAlign: TextAlign.center,
              style: theme.textTheme.labelLarge?.copyWith(
                color: theme.colorScheme.primary,
              ),
            ),
          const Divider(height: AppSpacing.xl),
          PointsLine(
            title: l10n.pointsPlayerPoints,
            value: signedPoints(breakdown.playerPoints, locale),
          ),
          if (captain != null) ...[
            PointsLine(
              title: l10n.pointsCaptainBonus(captain.multiplier),
              value: signedPoints(breakdown.captainBonus, locale),
            ),
            PointsLine(
              title: l10n.fantasyCaptain,
              value: captain.player.lastName,
            ),
          ],
          if (breakdown.transferCost != 0)
            PointsLine(
              title: l10n.pointsTransferCost,
              value: signedPoints(-breakdown.transferCost, locale),
            ),
          if (breakdown.adjustment != 0)
            PointsLine(
              title: l10n.ruleManualAdjustment,
              value: signedPoints(breakdown.adjustment, locale),
            ),
          if (rank != null)
            PointsLine(
              title: l10n.pointsRank,
              value: plainPoints(rank, locale),
            ),
        ],
      ),
    );
  }
}
