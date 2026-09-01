import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Что можно сделать с выбранным игроком.
///
/// Второй путь к перестановке рядом с перетаскиванием (решение kickoff 4b) и
/// **единственный** путь к повязке: длинное нажатие занято перетаскиванием, а
/// на карточку шириной 96 логических пикселей кнопка капитана не помещается.
///
/// Кнопки, а не жесты: их видит скринридер, их нажимает widget-тест и их
/// показывает web-прогон, где длинного нажатия нет вовсе.
class SquadSelectionBar extends StatelessWidget {
  /// Создаёт панель действий над выбранным игроком.
  const SquadSelectionBar({
    required this.player,
    required this.isStarter,
    required this.onCaptain,
    required this.onViceCaptain,
    required this.onReplace,
    required this.onCancel,
    super.key,
  });

  /// Выбранный игрок.
  final SquadPlayer player;

  /// Он в стартовом составе: повязку можно дать только ему (§4.1).
  final bool isStarter;

  /// Назначить капитаном.
  final VoidCallback onCaptain;

  /// Назначить вице-капитаном.
  final VoidCallback onViceCaptain;

  /// Поменять его на другого игрока той же линии — трансфер (§4.1).
  ///
  /// Здесь же, а не отдельным входом: у собранного состава свободных мест
  /// нет, и место на поле, с которого начинается выбор игрока, — это место
  /// уже выбранного.
  final VoidCallback onReplace;

  /// Снять выделение.
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Material(
      color: theme.colorScheme.surfaceContainerHigh,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
          AppSpacing.lg,
          0,
          AppSpacing.sm,
          AppSpacing.sm,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    l10n.fantasyPlayerSelected(player.player.lastName),
                    style: theme.textTheme.titleSmall,
                  ),
                ),
                // Отмена — крестиком в углу, а не третьей кнопкой в ряду: на
                // 390 три надписи в строку не помещаются, и переносилась именно
                // она — самое частое действие панели оказывалось на отдельной
                // строке ниже двух редких.
                IconButton(
                  onPressed: onCancel,
                  tooltip: l10n.fantasyCancelSelection,
                  icon: const Icon(Icons.close),
                ),
              ],
            ),
            Text(l10n.fantasySwapHint, style: theme.textTheme.bodySmall),
            // Почему кнопки повязок недоступны, сказано словами: недоступная
            // кнопка без объяснения читается как поломка, а не как правило.
            if (!isStarter)
              Text(
                l10n.fantasyCaptainFromStarters,
                style: theme.textTheme.bodySmall,
              ),
            Wrap(
              spacing: AppSpacing.sm,
              children: [
                TextButton(
                  onPressed: isStarter ? onCaptain : null,
                  child: Text(l10n.fantasyMakeCaptain),
                ),
                TextButton(
                  onPressed: isStarter ? onViceCaptain : null,
                  child: Text(l10n.fantasyMakeViceCaptain),
                ),
                // Замена доступна и запасному: трансфер к стартовому составу
                // отношения не имеет — меняется набор пятнадцати.
                TextButton(
                  onPressed: onReplace,
                  child: Text(l10n.fantasyReplacePlayer),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
