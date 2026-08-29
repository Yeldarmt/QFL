import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Лента туров: выбранный подсвечен, при открытии экран прокручен к нему.
///
/// Прокрутка к выбранному туру обязательна: в сезоне 26 туров, текущий —
/// двадцатый с чем-то, и без неё пользователь каждый раз открывает экран на
/// первом туре, то есть на матчах марта.
class RoundStrip extends StatefulWidget {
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
  State<RoundStrip> createState() => _RoundStripState();
}

class _RoundStripState extends State<RoundStrip> {
  final _chipKeys = <int, GlobalKey>{};

  @override
  void initState() {
    super.initState();
    _scrollToSelectedAfterFrame();
  }

  @override
  void didUpdateWidget(RoundStrip oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.selected != widget.selected) _scrollToSelectedAfterFrame();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return SizedBox(
      height: 48,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
        itemCount: widget.rounds.length,
        separatorBuilder: (context, index) =>
            const SizedBox(width: AppSpacing.sm),
        itemBuilder: (context, index) {
          final round = widget.rounds[index];
          return Center(
            key: _chipKeys.putIfAbsent(round, GlobalKey.new),
            child: ChoiceChip(
              label: Text(l10n.roundLabel(round)),
              selected: round == widget.selected,
              onSelected: (_) => widget.onSelected(round),
            ),
          );
        },
      ),
    );
  }

  void _scrollToSelectedAfterFrame() {
    // Прокручивать можно только после того, как чипы построены: до первого
    // кадра у них нет ни размеров, ни положения.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final chipContext = _chipKeys[widget.selected]?.currentContext;
      if (chipContext == null || !mounted) return;
      Scrollable.ensureVisible(
        chipContext,
        alignment: 0.5,
        duration: const Duration(milliseconds: 200),
      );
    });
  }
}
