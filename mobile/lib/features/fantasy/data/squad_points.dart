import 'package:flutter/foundation.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';

/// Очки игрока на карточке поля: число и то, как его читать (этап 6a).
@immutable
class SlotPoints {
  /// Создаёт подпись очков.
  const SlotPoints({required this.value, required this.isDimmed, this.subRole});

  /// Число на карточке; `null` — тур ещё не считали, вместо числа «—».
  ///
  /// У игрока в зачёте — с множителем повязки, как в FPL: сумма чисел на
  /// карточках зачёта тогда равна очкам игроков в итоге тура, и проверить её
  /// можно глазами. У не попавшего в зачёт — его собственные очки: они
  /// реальны, просто в итог не пошли.
  final int? value;

  /// Очки в итог не пошли: число приглушено, но не спрятано.
  final bool isDimmed;

  /// Роль в автозамене; `null` — игрок ни выходил, ни уходил.
  final SubRole? subRole;
}

/// Очки тура по игрокам — для карточек поля.
///
/// Каталогом, как цены (`PriceCatalog`): очки — факт тура, а не строки
/// состава, и пятнадцать карточек читают одну и ту же расшифровку. Правил
/// здесь нет: зачёт, множитель и автозамены приходят готовыми в
/// `RoundBreakdown` (расклад `reckoning` сервера), каталог только раскладывает
/// их по карточкам.
class SquadPoints {
  const SquadPoints._(this._byPlayer);

  /// Каталог из расшифровки тура.
  factory SquadPoints.of(RoundBreakdown breakdown) => SquadPoints._({
    for (final line in breakdown.lines)
      line.player.id: SlotPoints(
        value: !breakdown.isCounted
            ? null
            : line.isCounted
            ? line.points * line.multiplier
            : line.points,
        // До первого пересчёта зачёта нет ни у кого, и приглушить всех
        // значило бы сказать «никто не в зачёте» вместо «ещё не считали».
        isDimmed: breakdown.isCounted && !line.isCounted,
        subRole: line.subRole,
      ),
  });

  /// Пустой каталог: поле без очков (правка состава, трансферы).
  static const empty = SquadPoints._({});

  final Map<int, SlotPoints> _byPlayer;

  /// Очки игрока; `null` — карточка без строки очков.
  SlotPoints? operator [](int playerId) => _byPlayer[playerId];
}
