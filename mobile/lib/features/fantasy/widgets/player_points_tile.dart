import 'package:flutter/material.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/rule_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/armband.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Игрок в расшифровке: за что именно ему начислено и сколько (§4.3).
///
/// Начисления показаны всегда, а не под раскрытием: DoD недели требует, чтобы
/// расшифровка отображалась **по каждому игроку**, и спрятать её за нажатием
/// значило бы, что человек, пришедший разбираться со спорным числом, сначала
/// должен догадаться нажать.
class PlayerPointsTile extends StatelessWidget {
  /// Создаёт строку игрока.
  const PlayerPointsTile({required this.line, super.key});

  /// Строка расшифровки одного игрока.
  final PlayerBreakdown line;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final locale = l10n.localeName;
    final note = _note(l10n);

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.sm,
        AppSpacing.lg,
        AppSpacing.sm,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  line.player.name,
                  style: theme.textTheme.titleSmall?.copyWith(
                    // Не попавший в зачёт приглушён, но не спрятан: его очки
                    // реальны, просто в итог не пошли.
                    color: line.isCounted
                        ? null
                        : theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ),
              // Повязка у ФАКТИЧЕСКОГО капитана: если назначенный на поле не
              // вышел, здесь стоит вице-капитан — тот, чьи очки удвоились.
              if (line.isCaptain) ...[
                Armband(
                  short: l10n.fantasyCaptainShort,
                  full: l10n.fantasyCaptain,
                ),
                const SizedBox(width: AppSpacing.sm),
              ],
              Text(
                plainPoints(line.points, locale),
                style: theme.textTheme.titleSmall,
              ),
            ],
          ),
          if (note != null)
            Text(
              note,
              style: theme.textTheme.labelSmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          for (final entry in line.entries)
            _EntryLine(
              title: ruleCodeLabel(entry.ruleCode, l10n),
              points: entry.points,
              isVoided: entry.isVoided ?? false,
            ),
        ],
      ),
    );
  }

  /// Что случилось с игроком в этом туре; `null` — ничего особенного.
  ///
  /// Автозамена важнее незачёта и проверяется первой: вышедший со скамейки
  /// как раз В зачёте, а ушедший с поля объясняется именно заменой, а не общим
  /// «не в зачёте».
  String? _note(AppL10n l10n) => switch (line.subRole) {
    SubRole.cameOn => l10n.pointsCameOn,
    SubRole.wentOff => l10n.pointsWentOff,
    null => line.isCounted ? null : l10n.pointsNotCounted,
  };
}

class _EntryLine extends StatelessWidget {
  const _EntryLine({
    required this.title,
    required this.points,
    required this.isVoided,
  });

  final String title;
  final int points;
  final bool isVoided;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    // Отменённое после VAR зачёркнуто и подписано словами: одного
    // зачёркивания мало — скринридер его не читает, а §4.3 требует, чтобы
    // упавшие очки были объяснены.
    final style = theme.textTheme.bodyMedium?.copyWith(
      color: isVoided ? theme.colorScheme.onSurfaceVariant : null,
      decoration: isVoided ? TextDecoration.lineThrough : null,
    );

    return Padding(
      padding: const EdgeInsets.only(top: AppSpacing.xs),
      child: Row(
        children: [
          Expanded(child: Text(title, style: style)),
          if (isVoided) ...[
            Text(
              l10n.pointsVoided,
              style: theme.textTheme.labelSmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
            const SizedBox(width: AppSpacing.sm),
          ],
          Text(signedPoints(points, l10n.localeName), style: style),
        ],
      ),
    );
  }
}
