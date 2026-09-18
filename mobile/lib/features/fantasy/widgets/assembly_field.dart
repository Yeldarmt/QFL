import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/fantasy/data/squad_assembly.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Поле, пока состав собирается: пятнадцать мест по амплуа (§4.1).
///
/// Отдельно от `SquadField`, потому что показывает другое: у собираемого
/// состава нет ни старта, ни скамейки, ни повязок — есть линии и свободные
/// места на них. Разделение на старт и скамейку появляется в тот момент, когда
/// выбран пятнадцатый (`SquadAssembly.arrange`), и дальше рисует уже поле.
///
/// Тап по свободному месту открывает прайс-лист этой линии, тап по занятому —
/// тот же лист заменой: единственный вход в выбор игрока — место на поле
/// (решение kickoff этапа 5).
class AssemblyField extends StatelessWidget {
  /// Создаёт поле сбора состава.
  const AssemblyField({
    required this.assembly,
    required this.onSlot,
    super.key,
  });

  /// Что уже выбрано.
  final SquadAssembly assembly;

  /// Тап по месту линии: вторым аргументом — кто на нём стоит, `null` —
  /// место свободно.
  final void Function(PositionEnum position, PlayerPrice? picked) onSlot;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return ListView(
      // Как и на собранном поле: без этой физики «потянуть вниз» не работало
      // бы там, где помещается весь экран.
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.lg),
      children: [
        SectionTitle(
          title: l10n.fantasyAssemblyTitle,
          trailing: l10n.fantasySquadCount(assembly.filled, squadSize),
        ),
        Padding(
          padding: const EdgeInsets.fromLTRB(
            AppSpacing.lg,
            AppSpacing.xs,
            AppSpacing.lg,
            AppSpacing.md,
          ),
          child: Text(
            l10n.fantasyAssemblyBody,
            style: theme.textTheme.bodySmall,
          ),
        ),
        for (final (position, quota) in squadScheme)
          PositionRow(
            position: position,
            slots: [
              for (final pick in assembly.of(position))
                SquadSlot(
                  player: SquadPlayer(
                    player: pick.player,
                    club: pick.club,
                    isStarter: true,
                    benchOrder: null,
                    isCaptain: false,
                    isViceCaptain: false,
                  ),
                  onTap: () => onSlot(position, pick),
                ),
              for (
                var slot = assembly.of(position).length;
                slot < quota;
                slot++
              )
                SquadSlot(onTap: () => onSlot(position, null)),
            ],
          ),
      ],
    );
  }
}
