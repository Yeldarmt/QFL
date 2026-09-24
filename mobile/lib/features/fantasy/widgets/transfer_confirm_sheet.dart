import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/fantasy/data/transfer_diff.dart';
import 'package:qfl/features/fantasy/data/transfer_preview.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Спрашивает подтверждение трансферов; `true` — человек подтвердил.
///
/// Шаг перед записью, а не после неё (решение kickoff этапа 1 недели 11):
/// штраф за трансфер списывается ОЧКАМИ и не возвращается ничем — ни отменой
/// правки, ни обратной заменой, — поэтому последнее слово человек говорит,
/// глядя на цену и на имена, а не на поле, где цена стоит в шапке мелко.
///
/// Закрытие листа жестом читается как отказ: `showModalBottomSheet` вернёт
/// `null`, и правка останется на экране несохранённой. Терять её молча нельзя
/// — человек её набирал.
Future<bool> showTransferConfirm(
  BuildContext context, {
  required TransferDiff diff,
}) async =>
    await showModalBottomSheet<bool>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (context) => _TransferConfirm(diff: diff),
    ) ??
    false;

class _TransferConfirm extends StatelessWidget {
  const _TransferConfirm({required this.diff});

  final TransferDiff diff;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final preview = diff.preview;

    return SafeArea(
      child: SingleChildScrollView(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          mainAxisSize: MainAxisSize.min,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg,
                AppSpacing.lg,
                AppSpacing.lg,
                0,
              ),
              // Заголовок листа — заголовок и для скринридера, как в листе
              // фишек, выбора игрока и панели. Кеглем тоже как у них
              // (`titleMedium`): шесть листов проекта подписаны одинаково, и
              // седьмой, крупнее остальных, читался бы как лист другого рода.
              child: Semantics(
                header: true,
                child: Text(
                  l10n.transfersConfirmTitle,
                  style: theme.textTheme.titleMedium,
                ),
              ),
            ),
            // Списки в порядке «кто ушёл — кто пришёл»: человек проверяет
            // правку тем же порядком, каким её делал.
            _Side(title: l10n.transfersLeaving, players: diff.outgoing),
            _Side(title: l10n.transfersJoining, players: diff.incoming),
            const Divider(height: AppSpacing.xl),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
              child: Row(
                children: [
                  Expanded(
                    // Число трансферов берётся у предпросмотра, а не у длины
                    // списков: списки называют тех, кого нашли в прайс-листе
                    // серии, а считает движок по идентификаторам.
                    child: Text(
                      l10n.fantasyTransfersMade(preview.transfers),
                      style: theme.textTheme.titleMedium,
                    ),
                  ),
                  Text(
                    preview.isFree
                        ? l10n.transfersCostFree
                        : l10n.fantasyTransferCost(preview.cost),
                    style: theme.textTheme.titleMedium?.copyWith(
                      color: preview.isFree
                          ? theme.colorScheme.onSurface
                          : theme.colorScheme.error,
                    ),
                  ),
                ],
              ),
            ),
            // Платная правка объясняется словами: «−8 ұпай» говорит, сколько,
            // но не говорит, почему их столько и когда они спишутся.
            if (!preview.isFree)
              Padding(
                padding: const EdgeInsets.fromLTRB(
                  AppSpacing.lg,
                  AppSpacing.sm,
                  AppSpacing.lg,
                  0,
                ),
                child: Text(
                  l10n.transfersCostExplained(transferPenalty),
                  style: theme.textTheme.bodySmall?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ),
            Padding(
              padding: const EdgeInsets.all(AppSpacing.lg),
              child: Row(
                spacing: AppSpacing.sm,
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: () => Navigator.of(context).pop(false),
                      child: Text(l10n.transfersConfirmCancel),
                    ),
                  ),
                  Expanded(
                    child: FilledButton(
                      onPressed: () => Navigator.of(context).pop(true),
                      child: Text(l10n.transfersConfirmApply),
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

/// Одна сторона правки: кто уходит или кто приходит.
///
/// Пустой список — законное состояние, а не сбой: игрока, которого нет в
/// прайс-листе серии, назвать нечем, и выдуманной строки под заголовком не
/// будет. Сколько всего трансферов, скажет итог ниже.
class _Side extends StatelessWidget {
  const _Side({required this.title, required this.players});

  final String title;
  final List<PlayerPrice> players;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(title: title),
        for (final player in players)
          ListTile(
            dense: true,
            // Имя целиком, как в строке прайс-листа, а не фамилия, как на
            // карточке поля: на карточке фамилию сокращает ширина в 96 точек,
            // а здесь человек подтверждает трату очков — и должен узнать
            // игрока наверняка, включая однофамильца.
            title: Text(player.player.name),
            subtitle: Text(player.position.label(l10n)),
            trailing: Text(Money.parse(player.price).format(l10n.localeName)),
          ),
      ],
    );
  }
}
