import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Итог тура: из чего он сложился и чему равен (§4.3).
///
/// Слагаемые показаны по одному, а не свёрнуты в число, потому что в этом весь
/// смысл экрана: пользователь, у которого очки не сошлись с ожиданием, обязан
/// увидеть, где именно они разошлись, — иначе первый спорный случай стоит
/// доверия ко всему продукту.
///
/// Показывается серверный `total`, а не сумма, посчитанная здесь: он источник
/// истины и попадает в таблицы лиг. Сходимость одного с другим держит тест
/// бэкенда, складывающий ответ клиентской формулой.
class RoundSummary extends StatelessWidget {
  /// Создаёт карточку итога.
  const RoundSummary({required this.breakdown, super.key});

  /// Расшифровка тура.
  final RoundBreakdown breakdown;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final locale = l10n.localeName;
    final round = breakdown.round;
    final status = round.round.status;
    final chip = round.chip;
    final rank = round.rank;

    return Card(
      margin: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.sm,
        AppSpacing.lg,
        AppSpacing.lg,
      ),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (status != null) _Status(status: status),
            if (chip != null) ...[
              const SizedBox(height: AppSpacing.sm),
              Text(
                l10n.pointsChipPlayed(chip.label(l10n)),
                style: theme.textTheme.labelLarge,
              ),
            ],
            const SizedBox(height: AppSpacing.lg),
            _Line(
              title: l10n.pointsPlayerPoints,
              value: signedPoints(breakdown.playerPoints, locale),
            ),
            // Повязка — отдельным слагаемым, а не удвоенной суммой игрока:
            // критерий приёмки требует видеть множитель, а не догадываться о
            // нём по подозрительно круглому числу.
            if (breakdown.captainBonus != 0)
              _Line(
                title: l10n.pointsCaptainBonus(_multiplierOf(breakdown)),
                value: signedPoints(breakdown.captainBonus, locale),
              ),
            if (breakdown.transferCost != 0)
              _Line(
                title: l10n.pointsTransferCost,
                value: signedPoints(-breakdown.transferCost, locale),
              ),
            // Ручная корректировка (§4.3) — видимой строкой с кодом, иначе
            // сумма слагаемых спорила бы с итогом молча.
            if (breakdown.adjustment != 0)
              _Line(
                title: l10n.ruleManualAdjustment,
                value: signedPoints(breakdown.adjustment, locale),
              ),
            const Divider(height: AppSpacing.xl),
            _Line(
              title: l10n.pointsTotal,
              value: plainPoints(round.total ?? 0, locale),
              emphasized: true,
            ),
            if (rank != null)
              _Line(title: l10n.pointsRank, value: plainPoints(rank, locale)),
          ],
        ),
      ),
    );
  }

  /// Множитель повязки для подписи строки.
  ///
  /// Берётся у капитана, а не из расклада напрямую: строка бонуса без капитана
  /// не показывается вовсе, и спрашивать множитель в этом случае не у кого.
  int _multiplierOf(RoundBreakdown breakdown) {
    for (final line in breakdown.lines) {
      if (line.isCaptain) return line.multiplier;
    }
    return 1;
  }
}

class _Status extends StatelessWidget {
  const _Status({required this.status});

  final FantasyRoundStatusEnum status;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final body = status.body(l10n);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          status.label(l10n),
          style: theme.textTheme.titleSmall?.copyWith(
            color: theme.colorScheme.primary,
          ),
        ),
        // Почему цифры такие — словами и отдельной строкой: «идёт» без
        // объяснения выглядит подписью, а не предупреждением, что очки ещё
        // изменятся.
        if (body != null)
          Text(
            body,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
      ],
    );
  }
}

class _Line extends StatelessWidget {
  const _Line({
    required this.title,
    required this.value,
    this.emphasized = false,
  });

  final String title;
  final String value;
  final bool emphasized;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final style = emphasized
        ? theme.textTheme.titleMedium
        : theme.textTheme.bodyMedium;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
      child: Row(
        children: [
          Expanded(child: Text(title, style: style)),
          Text(value, style: style),
        ],
      ),
    );
  }
}
