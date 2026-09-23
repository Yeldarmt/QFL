import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/fantasy/data/transfer_preview.dart';
import 'package:qfl/features/fantasy/widgets/deadline_countdown.dart';
import 'package:qfl/features/fantasy/widgets/header_fact.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Шапка экрана трансферов: тур с отсчётом, бесплатные, цена и бюджет.
///
/// Четыре числа, по которым человек решает, менять ли игрока (снимок
/// `17.17.50.jpg`), и все четыре стоят НАД прокруткой: §8 требует держать
/// бюджет и трансферы на виду всегда, а цена правки — то самое, ради чего у
/// записи появился шаг подтверждения.
///
/// Блока фишек, который стоит здесь у FPL, нет и не будет в этой серии
/// (решение kickoff этапа 1 недели 11): Wildcard недоступен серии из восьми
/// туров (§4.1), Free Hit у нас нет вовсе, а «Тройной капитан» и «Скамейка в
/// дело» — про очки, а не про трансферы, и живут листом фишек на «Моей
/// команде».
class TransfersHeader extends StatelessWidget {
  /// Создаёт шапку трансферов.
  const TransfersHeader({
    required this.round,
    required this.freeTransfers,
    required this.onDeadlinePassed,
    required this.budgetLeft,
    this.preview,
    super.key,
  });

  /// Открытый тур: его номер и дедлайн.
  final FantasyRoundShort round;

  /// Бесплатных трансферов на входе в тур; `null` — считать нечего.
  final int? freeTransfers;

  /// Дедлайн прошёл, пока экран открыт.
  final VoidCallback onDeadlinePassed;

  /// Во что обойдётся правка, если сохранить её сейчас; `null` — нечего.
  final TransferPreview? preview;

  /// Остаток бюджета — уже с учётом несохранённого, если его есть по чему
  /// считать: складывает его экран, а не шапка (§11).
  final Money budgetLeft;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final locale = l10n.localeName;
    final preview = this.preview;
    // Остаток бесплатных — из предпросмотра, а не из ответа сервера: сервер
    // называет их числом НА ВХОДЕ в тур (`free_transfers_for`), то есть без
    // учёта правки, которую человек делает прямо сейчас. Именно этот экран её
    // и делает.
    final free = preview?.freeLeft ?? freeTransfers;

    return Material(
      color: theme.colorScheme.surfaceContainerHighest,
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.md,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    l10n.roundLabel(round.round),
                    style: theme.textTheme.titleMedium,
                  ),
                ),
                DeadlineCountdown(
                  deadline: round.deadlineAt,
                  onExpired: onDeadlinePassed,
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.sm),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (free != null)
                  Expanded(
                    child: HeaderFact(
                      label: l10n.fantasyTransfersLabel,
                      value: '$free',
                    ),
                  ),
                Expanded(
                  child: HeaderFact(
                    label: l10n.transfersCostLabel,
                    // Ноль, а не прочерк: правка без трансферов не «непонятно
                    // сколько стоит», она стоит ноль. Прочерк здесь читался бы
                    // как «цена неизвестна» ровно тогда, когда она известна
                    // лучше всего.
                    // «Тегін», а не «−0 ұпай»: ключ цены несёт минус в самой
                    // строке, и ноль в нём читался бы как потеря нуля очков.
                    value: preview == null || preview.isFree
                        ? l10n.transfersCostFree
                        : l10n.fantasyTransferCost(preview.cost),
                    // Цветом — только настоящая потеря очков: бесплатная
                    // правка тревоги не стоит.
                    isAlert: !(preview?.isFree ?? true),
                  ),
                ),
                Expanded(
                  child: HeaderFact(
                    label: l10n.fantasyBudgetLabel,
                    value: budgetLeft.format(locale),
                  ),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
