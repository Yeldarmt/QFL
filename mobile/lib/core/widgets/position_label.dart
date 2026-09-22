import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подпись амплуа: заголовок линии, подпись места на скамейке, группа списка.
///
/// В ядре, а не в поле состава, по той же причине, что и `Armband`: подпись
/// рисуют три места — собираемое поле, скамейка собранного и состав списком, —
/// и вторая копия разошлась бы с первой на первой же правке размера.
///
/// Вместе со стилем виджет несёт решение о семантике: амплуа каждой карточки
/// уже звучит в ней самой (`SquadSlot`), и без исключения скринридер
/// произносил бы его дважды — сперва подписью, потом в каждом месте под ней
/// (найдено pro-review этапа 5 недели 9).
///
/// Две строки допускаются намеренно: над карточкой скамейки в 96 точек
/// «Жартылай қорғаушы» в одну не встаёт, а сократить амплуа нечем — казахских
/// аббревиатур амплуа в продукте нет, и выдумывать их здесь значило бы вводить
/// термин мимо §12.
class PositionLabel extends StatelessWidget {
  /// Создаёт подпись амплуа.
  const PositionLabel({required this.position, super.key});

  /// Амплуа, которое подписывается.
  final PositionEnum position;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return ExcludeSemantics(
      child: Text(
        position.label(AppL10n.of(context)),
        textAlign: TextAlign.center,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
        // `labelMedium`, как подзаголовок амплуа в составах матча
        // (`match_lineups.dart`, `_GroupTitle`): строка одна и та же
        // (`position.label`) и роль одна и та же — размер обязан совпадать.
        style: theme.textTheme.labelMedium?.copyWith(
          color: theme.colorScheme.onSurfaceVariant,
        ),
      ),
    );
  }
}
