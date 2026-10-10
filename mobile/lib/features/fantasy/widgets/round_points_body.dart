import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/data/squad_points.dart';
import 'package:qfl/features/fantasy/squad_view_providers.dart';
import 'package:qfl/features/fantasy/widgets/player_points_tile.dart';
import 'package:qfl/features/fantasy/widgets/round_total_card.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_view_switch.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Очки тура: состав на поле с очками на карточках или расшифровкой списком
/// (этап 6a закрытого теста).
///
/// Один виджет на два экрана — «Тур қорытындысы» и «Менің командам» без
/// открытого тура: замороженный состав с очками там и там один и тот же, и
/// вторая вёрстка разошлась бы с первой на первой же правке подписи.
///
/// Поле — по умолчанию, как вкладка «Points» в FPL: тестер ищет СВОЮ КОМАНДУ,
/// а не таблицу начислений. Расшифровка списком никуда не делась — она за
/// переключателем и объясняет каждое число (§4.3). Переключатель общий с
/// «Менің командам» (`squadViewModeProvider`): человек, выбравший список,
/// выбрал его как способ смотреть на состав, а не на один экран.
class RoundPointsBody extends ConsumerWidget {
  /// Создаёт тело очков тура [breakdown].
  const RoundPointsBody({
    required this.breakdown,
    this.header = const [],
    super.key,
  });

  /// Расшифровка тура.
  final RoundBreakdown breakdown;

  /// Что стоит над итогом тура в той же прокрутке.
  final List<Widget> header;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);

    // Состава в туре не было вовсе — команда завелась позже. Нули объяснили бы
    // это как «ничего не набрал», то есть не объяснили бы.
    if (breakdown.lines.isEmpty) {
      return ScrollableStatus(
        child: StatusView(
          icon: Icons.groups_outlined,
          title: l10n.pointsNoSquadTitle,
        ),
      );
    }

    final mode = ref.watch(squadViewModeProvider);
    final summary = [
      ...header,
      // «Ещё не считали» — не то же самое, что «набрал ноль»: итог нулём
      // соврал бы, что тур уже подвели.
      if (!breakdown.isCounted)
        Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Text(
            l10n.pointsNotCountedYet,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        )
      else
        RoundTotalCard(breakdown: breakdown),
    ];

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SquadViewSwitch(
          mode: mode,
          onChanged: ref.read(squadViewModeProvider.notifier).show,
        ),
        Expanded(
          child: switch (mode) {
            SquadViewMode.pitch => SquadField(
              // Наследование снимается: тур без своих строк сервер отдаёт
              // составом прошлого тура с `is_inherited` (`teams.squad_of`), и
              // плашка «останется так, если не менять» на сыгранном туре
              // была бы неправдой — менять уже нечего.
              layout: SquadLayout.of(
                breakdown.round.squad.copyWith(isInherited: false),
              ),
              // Плашка замка здесь была бы шумом: экран очков открывают
              // ровно для замороженного тура, и «состав уже не изменить»
              // ничего не сообщает.
              isLocked: false,
              points: SquadPoints.of(breakdown),
              header: summary,
            ),
            SquadViewMode.list => ListView(
              // Своя позиция прокрутки у каждого представления — по той же
              // причине, что у поля состава (`SquadField`).
              key: PageStorageKey(mode),
              // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
              // `RefreshIndicator` не срабатывает, когда содержимое короче
              // экрана и прокручивать нечего.
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.only(bottom: AppSpacing.xxl),
              children: [
                ...summary,
                SectionTitle(title: l10n.pointsStarters),
                for (final (_, lines) in breakdown.starters)
                  for (final line in lines) PlayerPointsTile(line: line),
                SectionTitle(title: l10n.pointsBench),
                for (final line in breakdown.bench)
                  PlayerPointsTile(line: line),
              ],
            ),
          },
        ),
      ],
    );
  }
}
