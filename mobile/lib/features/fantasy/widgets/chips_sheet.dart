import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/busy_filled_button.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Открывает лист фишек открытого тура (§4.1).
Future<void> showChipsSheet(BuildContext context) => showModalBottomSheet<void>(
  context: context,
  useSafeArea: true,
  builder: (context) => const _ChipsSheet(),
);

/// Фишки серии: включить и снять до дедлайна.
///
/// Читает команду и серию сам, а не получает их параметрами: включение фишки
/// возвращает команду целиком, и лист обязан показать новое состояние, не
/// закрываясь, — иначе человек, включивший фишку, не увидит, что она включена.
class _ChipsSheet extends ConsumerStatefulWidget {
  const _ChipsSheet();

  @override
  ConsumerState<_ChipsSheet> createState() => _ChipsSheetState();
}

class _ChipsSheetState extends ConsumerState<_ChipsSheet> {
  /// Запрос в полёте: вторая фишка не включается, пока не ответила первая.
  bool _isBusy = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final team = ref.watch(myTeamProvider).value;
    final series = ref.watch(fantasySeriesProvider).value?.value;
    if (team == null) return const SizedBox.shrink();

    final played = team.chip;
    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: AppSpacing.md),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  // Заголовок листа — заголовок и для скринридера, как в
                  // листе выбора языка и в прайс-листе.
                  Semantics(
                    header: true,
                    child: Text(
                      l10n.fantasyChipsTitle,
                      style: theme.textTheme.titleMedium,
                    ),
                  ),
                  const SizedBox(height: AppSpacing.xs),
                  // Правило §4.1 словами: недоступная фишка без объяснения
                  // читается как поломка, а не как правило игры.
                  Text(
                    l10n.fantasyChipsRule,
                    style: theme.textTheme.bodySmall,
                  ),
                ],
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            for (final chip in ChipEnum.$valuesDefined)
              // Wildcard в короткой серии не показывается вовсе (§4.1: он
              // даётся серии длиннее восьми туров): недоступная кнопка
              // обещала бы фишку, которой в этой серии не существует.
              if (chip != ChipEnum.wildcard ||
                  (series?.wildcardAvailable ?? false))
                _ChipTile(
                  chip: chip,
                  isPlayed: played == chip,
                  // Ключи `chips_used` — коды фишек контракта, те же, что
                  // приезжают в `chip`.
                  isSpent: team.chipsUsed.containsKey(chip.json),
                  // Одна фишка на тур: занятый тур закрывает остальные две.
                  isRoundTaken: played != null && played != chip,
                  isBusy: _isBusy,
                  onPlay: () => _act(
                    () => ref.read(myTeamProvider.notifier).playChip(chip),
                    l10n.fantasyChipPlayedToast,
                  ),
                  onCancel: () => _act(
                    () => ref.read(myTeamProvider.notifier).cancelChip(),
                    l10n.fantasyChipCancelledToast,
                  ),
                ),
          ],
        ),
      ),
    );
  }

  /// Выполняет [action] и сообщает исход.
  ///
  /// Отказ показывается подписью кода (`chip_spent`, `chip_unavailable`,
  /// `round_locked`) и лист не закрывает: причина отказа относится к тому, на
  /// что человек только что смотрел.
  Future<void> _act(Future<void> Function() action, String done) async {
    if (_isBusy) return;
    final l10n = AppL10n.of(context);
    final messenger = ScaffoldMessenger.of(context);

    setState(() => _isBusy = true);
    try {
      await action();
      messenger.showSnackBar(SnackBar(content: Text(done)));
    } on ApiException catch (error) {
      messenger.showSnackBar(
        SnackBar(content: Text(apiErrorLabel(error, l10n))),
      );
    } finally {
      if (mounted) setState(() => _isBusy = false);
    }
  }
}

/// Одна фишка: что она делает и что с ней можно сделать сейчас.
class _ChipTile extends StatelessWidget {
  const _ChipTile({
    required this.chip,
    required this.isPlayed,
    required this.isSpent,
    required this.isRoundTaken,
    required this.isBusy,
    required this.onPlay,
    required this.onCancel,
  });

  final ChipEnum chip;

  /// Сыграна в открытом туре — её ещё можно снять.
  final bool isPlayed;

  /// Сыграна в этой серии: второй раз её не дадут.
  final bool isSpent;

  /// В туре уже играет другая фишка.
  final bool isRoundTaken;

  final bool isBusy;
  final VoidCallback onPlay;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    // Название — общее с экраном очков (`ChipLabel`), объяснение живёт здесь:
    // оно нужно только там, где фишку включают.
    final title = chip.label(l10n);
    final body = switch (chip) {
      ChipEnum.tripleCaptain => l10n.fantasyChipTripleCaptainBody,
      ChipEnum.benchBoost => l10n.fantasyChipBenchBoostBody,
      ChipEnum.wildcard => l10n.fantasyChipWildcardBody,
      ChipEnum.$unknown => '',
    };
    // Сыгранная в прошлом туре фишка недоступна навсегда, занятый тур —
    // только пока другая фишка стоит в нём.
    final refusal = switch ((isPlayed, isSpent, isRoundTaken)) {
      (true, _, _) => l10n.fantasyChipActive,
      (_, true, _) => l10n.errorChipSpent,
      (_, _, true) => l10n.fantasyChipsRule,
      _ => null,
    };

    return ListTile(
      title: Text(title),
      subtitle: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(body),
          // Почему фишка недоступна — словами и отдельной строкой: сказанное
          // одним `Text.rich` не читается ни поиском по тексту, ни
          // скринридером как отдельная мысль.
          if (refusal != null)
            Text(
              refusal,
              style: theme.textTheme.labelSmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
        ],
      ),
      isThreeLine: refusal != null,
      trailing: isPlayed
          ? TextButton(
              onPressed: isBusy ? null : onCancel,
              child: Text(l10n.fantasyChipCancel),
            )
          : BusyFilledButton(
              label: l10n.fantasyChipPlay,
              onPressed: isSpent || isRoundTaken ? null : onPlay,
              isBusy: isBusy,
            ),
    );
  }
}
