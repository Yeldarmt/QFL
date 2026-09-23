import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/fantasy/squad_view_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Переключатель представления состава: газон или список.
///
/// Стоит закреплённым под шапкой, а не первой строкой прокрутки, как в FPL:
/// оба представления — прокручиваемые списки, и внутри прокрутки переключатель
/// пришлось бы рисовать в каждом из них либо тянуть общую обёртку ради одной
/// строки. Цена решения — сорок с небольшим точек высоты, занятых всегда
/// (решение kickoff этапа 5 недели 10).
///
/// Общий для «Моей команды» и экрана трансферов: оба показывают один и тот же
/// состав двумя представлениями, и режим у них общий (`squadViewModeProvider`)
/// — человек, переключившийся на список, ждёт список и на соседнем экране.
///
/// `SegmentedButton`, а не пара кнопок: роль переключателя, выбранное
/// состояние и подпись «выбрано из двух» приезжают вместе с ним — то же, что
/// на экране таблицы (`standings_screen.dart`).
class SquadViewSwitch extends StatelessWidget {
  /// Создаёт переключатель.
  const SquadViewSwitch({
    required this.mode,
    required this.onChanged,
    super.key,
  });

  /// Показанное сейчас представление.
  final SquadViewMode mode;

  /// Выбрано другое представление.
  final void Function(SquadViewMode mode) onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Padding(
      // Снизу отступа нет: под переключателем начинается прокрутка состава,
      // и своё верхнее поле она держит сама. Симметричные поля складывались с
      // ним и отрывали переключатель от того, что он переключает, на 24 точки.
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.sm,
        AppSpacing.lg,
        0,
      ),
      // По центру, а не во всю ширину: `Column` шапки растягивает своих детей,
      // и сегменты разъехались бы по краям экрана, оторвавшись друг от друга.
      child: Center(
        child: SegmentedButton<SquadViewMode>(
          segments: [
            ButtonSegment(
              value: SquadViewMode.pitch,
              label: Text(l10n.fantasySquadViewPitch),
            ),
            ButtonSegment(
              value: SquadViewMode.list,
              label: Text(l10n.fantasySquadViewList),
            ),
          ],
          selected: {mode},
          onSelectionChanged: (selection) => onChanged(selection.first),
        ),
      ),
    );
  }
}
