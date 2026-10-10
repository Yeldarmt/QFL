import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/features/fantasy/data/round_opponent_label.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Ячейка тура в сетке сложности: плашка во всю ячейку цвета уровня.
///
/// Как в FPL: число уровня не рисуется, сложность говорит заливка, а внутри —
/// код соперника и сторона поля. Отдельным виджетом, а не параметром
/// `OpponentLabel`: подпись с числом остаётся на карточке поля, в списке и в
/// панели игрока, где места под заливку нет. Сдвоенный тур — две плашки друг
/// под другом; пустой тур — прочерк.
class FixtureCell extends StatelessWidget {
  /// Создаёт ячейку с соперниками [opponents] одного тура.
  const FixtureCell({required this.opponents, super.key});

  /// Соперники клуба в туре; пусто — клуб не играет.
  final List<Opponent> opponents;

  @override
  Widget build(BuildContext context) {
    if (opponents.isEmpty) {
      return Center(
        child: Text(
          AppL10n.of(context).valueMissing,
          style: Theme.of(context).textTheme.bodySmall,
        ),
      );
    }

    return Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (var i = 0; i < opponents.length; i++) ...[
          if (i > 0) const SizedBox(height: AppSpacing.xs),
          _Plate(opponent: opponents[i]),
        ],
      ],
    );
  }
}

class _Plate extends ConsumerWidget {
  const _Plate({required this.opponent});

  final Opponent opponent;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final level = ref.watch(fixtureDifficultyProvider)[opponent.difficulty];
    // Цвет приходит из БД и бывает неразобранным, а шкалы может ещё не быть —
    // тогда плашка нейтральная, а соперник читается как прежде.
    final fill =
        parseHexColor(level?.color) ??
        theme.colorScheme.surfaceContainerHighest;
    final text = level == null
        ? theme.colorScheme.onSurface
        : readableOnFill(fill);
    final spoken = opponent.semanticsLabel(l10n);

    return Semantics(
      container: true,
      label: level == null
          ? spoken
          : '$spoken, ${l10n.fantasyOpponentDifficulty(level.name)}',
      child: ExcludeSemantics(
        child: DecoratedBox(
          decoration: BoxDecoration(
            color: fill,
            borderRadius: BorderRadius.circular(AppRadius.xs),
          ),
          child: Padding(
            padding: const EdgeInsets.symmetric(
              horizontal: AppSpacing.xs,
              vertical: AppSpacing.sm,
            ),
            child: FittedBox(
              fit: BoxFit.scaleDown,
              child: Text(
                opponent.label(l10n),
                maxLines: 1,
                softWrap: false,
                style: theme.textTheme.labelSmall?.copyWith(color: text),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
