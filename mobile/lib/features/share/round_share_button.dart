import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/share/share_providers.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/share/share_icon_button.dart';
import 'package:qfl/features/share/widgets/round_share_card.dart';
import 'package:qfl/features/share/widgets/share_card.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Кнопка «поделиться итогом тура» в шапке экрана очков.
class RoundShareButton extends ConsumerWidget {
  /// Создаёт кнопку для расшифровки [breakdown].
  const RoundShareButton({required this.breakdown, super.key});

  /// Расшифровка тура, которой делятся.
  final RoundBreakdown breakdown;

  @override
  Widget build(BuildContext context, WidgetRef ref) =>
      ShareIconButton(onShare: () => _share(context, ref));

  Future<bool> _share(BuildContext context, WidgetRef ref) {
    final round = breakdown.round;

    return ref
        .read(shareServiceProvider)
        .shareCard(
          context: context,
          card: RoundShareCard(
            breakdown: breakdown,
            teamName: round.team.name,
            emblemSymbol: round.team.emblemSymbol,
            emblemColor: round.team.emblemColor,
          ),
          size: shareCardSize,
          surface: ShareSurface.round,
          fileName: 'qfl-round-${round.round.round}.png',
          text: AppL10n.of(
            context,
          ).shareRoundCaption(round.round.round, round.total ?? 0),
        );
  }
}
