import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/team_emblem.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Холст карточки для шеринга: 360×450 логических точек.
///
/// Пропорция 4:5 — вертикаль, которую Telegram и WhatsApp показывают в ленте
/// целиком, не обрезая. При `pixelRatio` 3 это 1080×1350 пикселей.
const shareCardSize = Size(360, 450);

/// Каркас карточки: шапка с туром, содержимое, подвал с названием команды.
///
/// Общий у обеих карточек, потому что узнаваемость картинки держится именно
/// каркасом: получатель видит одну и ту же рамку и у состава, и у итога тура.
///
/// Отдельный виджет, а не переиспользованный экран (решение 2 kickoff):
/// `SquadField` прокручивается и тянет перетаскивание, `RoundTotalCard` не
/// имеет собственных границ — оба рассчитаны на экран, а не на холст.
class ShareCard extends StatelessWidget {
  /// Создаёт карточку тура [round] команды [teamName].
  const ShareCard({
    required this.round,
    required this.teamName,
    required this.emblemSymbol,
    required this.emblemColor,
    required this.child,
    super.key,
  });

  /// Номер тура — он же подпись в шапке.
  final int round;

  /// Название команды в подвале.
  final String teamName;

  /// Символ эмблемы команды — рядом с названием.
  final EmblemSymbolEnum emblemSymbol;

  /// Цвет эмблемы команды.
  final EmblemColorEnum emblemColor;

  /// Содержимое карточки.
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return DecoratedBox(
      decoration: BoxDecoration(color: theme.scaffoldBackgroundColor),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xl),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Text(
                  // Имя продукта берётся из локали, а не пишется в вёрстке:
                  // единственная строка на картинке, которая не переводится, —
                  // и та обязана жить в ARB (§11).
                  l10n.appTitle,
                  style: theme.textTheme.titleLarge?.copyWith(
                    color: theme.colorScheme.primary,
                  ),
                ),
                const Spacer(),
                Text(
                  l10n.roundLabel(round),
                  style: theme.textTheme.titleMedium?.copyWith(
                    color: theme.colorScheme.onSurfaceVariant,
                  ),
                ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            Expanded(child: child),
            const SizedBox(height: AppSpacing.lg),
            // Эмблема в подвале, у названия команды: она и на экране стоит
            // рядом с ним (`TeamHeader`), а картинку человек отправляет
            // вместо рассказа о своей команде — знак на ней и есть подпись.
            //
            // Эмблема рисуется кодами, а не грузится картинкой, поэтому в
            // растр она входит всегда: ждать перед снимком её не нужно, в
            // отличие от фото игроков (`SquadShareCard.imageUrls`).
            Row(
              children: [
                TeamEmblem(symbol: emblemSymbol, color: emblemColor),
                const SizedBox(width: AppSpacing.md),
                Expanded(
                  child: Text(
                    teamName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: theme.textTheme.titleMedium,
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
