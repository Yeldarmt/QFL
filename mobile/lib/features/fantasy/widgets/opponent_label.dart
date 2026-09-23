import 'package:flutter/material.dart';
import 'package:qfl/features/fantasy/data/round_opponent_label.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Соперник тура: короткая подпись глазам, название клуба целиком — вслух.
///
/// Виджетом, а не тремя копиями пары `Semantics` + `ExcludeSemantics`:
/// соперника
/// показывают карточка на газоне, строка списка и панель игрока, и связка
/// «код на экране, имя клуба скринридеру» в каждой из них была переписана
/// руками. Забыть её на четвёртом месте — значит прочитать вслух «АСТ» по
/// буквам; а цвет сложности соперника (FDR, неделя 11) приедет ровно сюда же.
class OpponentLabel extends StatelessWidget {
  /// Создаёт подпись соперника.
  const OpponentLabel({
    required this.opponent,
    this.style,
    this.isTight = false,
    super.key,
  });

  /// Соперник клуба в этом туре.
  final Opponent opponent;

  /// Стиль подписи; `null` — стиль по умолчанию для своего места.
  final TextStyle? style;

  /// Подпись стоит в тесноте карточки места (96 точек).
  ///
  /// Тогда она центрируется и ужимается в одну строку. В списке и в панели
  /// места хватает, и ужимать нечего.
  final bool isTight;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Semantics(
      label: opponent.semanticsLabel(l10n),
      child: ExcludeSemantics(
        child: Text(
          opponent.label(l10n),
          style: style,
          textAlign: isTight ? TextAlign.center : null,
          maxLines: isTight ? 1 : null,
          overflow: isTight ? TextOverflow.ellipsis : null,
        ),
      ),
    );
  }
}
