import 'package:flutter/material.dart';
import 'package:qfl/core/widgets/chip_strip.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Лента туров: выбранный подсвечен, при открытии экран прокручен к нему.
///
/// В ядре, а не в матчах: тем же виджетом переключается тур на экране очков
/// (§4.3), и номера там — туры серии фэнтези, а не календаря. Виджету всё
/// равно, чьи это номера, — он про выбор одного из списка.
///
/// Сама механика ленты (прокрутка к выбранному, раскладка чипов) живёт в
/// [ChipStrip] — её же переиспользует переключатель фаз рейтинга. Здесь
/// остаётся единственное, что у туров своё: подпись номера на языке интерфейса.
class RoundStrip extends StatelessWidget {
  /// Создаёт ленту туров.
  const RoundStrip({
    required this.rounds,
    required this.selected,
    required this.onSelected,
    super.key,
  });

  /// Номера туров календаря в порядке проведения.
  final List<int> rounds;

  /// Выбранный тур.
  final int? selected;

  /// Вызывается при выборе тура.
  final ValueChanged<int> onSelected;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return ChipStrip(
      items: [
        for (final round in rounds)
          (value: round, label: l10n.roundLabel(round)),
      ],
      selected: selected,
      // Позиции без номера в ленте туров нет: их строит список выше, и все они
      // с номером. Проверка вместо `!` — чтобы отсутствие тура не падало.
      onSelected: (round) {
        if (round != null) onSelected(round);
      },
    );
  }
}
