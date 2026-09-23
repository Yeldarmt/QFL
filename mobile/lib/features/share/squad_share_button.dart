import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/share/share_providers.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/squad_draft_providers.dart';
import 'package:qfl/features/share/share_icon_button.dart';
import 'package:qfl/features/share/widgets/share_card.dart';
import 'package:qfl/features/share/widgets/squad_share_card.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Кнопка «поделиться составом» в шапке «Моей команды».
class SquadShareButton extends ConsumerWidget {
  /// Создаёт кнопку для команды [team].
  const SquadShareButton({required this.team, super.key});

  /// Команда, чьим составом делятся.
  final MyTeam team;

  @override
  Widget build(BuildContext context, WidgetRef ref) =>
      ShareIconButton(onShare: () => _share(context, ref));

  Future<bool> _share(BuildContext context, WidgetRef ref) async {
    final round = team.round;
    if (round == null) return false;

    final card = SquadShareCard(
      // Делимся тем, что человек видит на поле, а не тем, что лежит на
      // сервере: он расставил состав и показывает именно эту расстановку.
      // Несохранённые правки в картинке честнее сохранённых — они на экране.
      layout:
          ref.read(squadDraftProvider)?.layout ??
          SquadLayout.of(team.squad),
      round: round.round,
      // Соперники — те же, что на поле: холст читает тот же провайдер, а не
      // разбирает пары тура во второй раз.
      opponents: ref.read(roundOpponentsProvider),
      teamName: team.name,
      emblemSymbol: team.emblemSymbol,
      emblemColor: team.emblemColor,
    );

    return ref
        .read(shareServiceProvider)
        .shareCard(
          context: context,
          card: card,
          size: shareCardSize,
          surface: ShareSurface.squad,
          fileName: 'qfl-squad-${round.round}.png',
          text: AppL10n.of(context).shareSquadCaption(round.round),
          images: card.imageUrls,
        );
  }
}
