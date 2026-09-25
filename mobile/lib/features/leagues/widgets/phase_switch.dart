import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/chip_strip.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Переключатель фаз рейтинга над таблицей лиги (§4.4, неделя 12).
///
/// Первая позиция — «за всю серию», и значение у неё пустое: на сервере это не
/// фаза, а отсутствие фильтра (`FantasyPhase`), и выражать его записью в базе
/// значило бы завести вторую копию границ серии.
///
/// Лентой чипов, а не `SegmentedButton`: сегментов тут до пяти, подписи —
/// казахские имена месяцев («Қыркүйек», «Желтоқсан»), и в ширину телефона они
/// не встают. Механика ленты общая с туром — [ChipStrip].
///
/// Под лентой печатаются края выбранной фазы номерами туров: имя месяца не
/// отвечает на единственный вопрос, который таблица фазы вызывает, — какие
/// туры в неё вошли. За всю серию подписи нет: там ответ «все».
class PhaseSwitch extends StatelessWidget {
  /// Создаёт переключатель фаз.
  const PhaseSwitch({
    required this.phases,
    required this.selected,
    required this.onSelected,
    super.key,
  });

  /// Начавшиеся фазы серии в порядке проведения.
  final List<FantasyPhase> phases;

  /// Выбранная фаза; `null` — за всю серию.
  final int? selected;

  /// Вызывается при выборе фазы.
  final ValueChanged<int?> onSelected;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final current = phases.where((phase) => phase.id == selected).firstOrNull;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        ChipStrip(
          items: [
            (value: null, label: l10n.leaguePhaseWholeSeries),
            for (final phase in phases) (value: phase.id, label: phase.name),
          ],
          selected: selected,
          onSelected: onSelected,
        ),
        if (current != null)
          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg,
              AppSpacing.xs,
              AppSpacing.lg,
              AppSpacing.sm,
            ),
            child: Text(
              l10n.leaguePhaseRounds(current.firstRound, current.lastRound),
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ),
      ],
    );
  }
}
