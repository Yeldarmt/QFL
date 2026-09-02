// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'substitution.dart';

part 'reckoning.freezed.dart';
part 'reckoning.g.dart';

/// Расклад зачёта тура: как из начислений получился итог (§4.3).
///
/// Отдаётся потому, что вывести его на клиенте нельзя. Начисления приходят всем пятнадцати.
/// игрокам, а в итог идут очки одиннадцати, и какие это одиннадцать — решают автозамены по.
/// схеме, подмена капитана вице-капитаном и фишка тура. Это правила игры, и §11 держит их.
/// на сервере: клиент, повторивший `lineup.effective_squad` на Dart, стал бы вторым.
/// источником истины и разошёлся бы с первым на ближайшей правке (решение kickoff этапа 6).
///
/// Без него расшифровка недостижима в главном своём критерии — сумма показанных строк.
/// обязана сходиться с итогом тура до очка (§10, метрика доверия).
@Freezed()
abstract class Reckoning with _$Reckoning {
  const factory Reckoning({
    required List<int> counted,

    /// Чьи очки удвоились по факту: им мог оказаться вице-капитан. Пусто, если на поле не вышел ни один из двоих.
    required int? captain,

    /// ×2 обычно, ×3 с тройным капитаном, ×1 если удваивать было некого.
    @JsonKey(name: 'captain_multiplier')
    required int captainMultiplier,
    required List<Substitution> substitutions,
  }) = _Reckoning;
  
  factory Reckoning.fromJson(Map<String, Object?> json) => _$ReckoningFromJson(json);
}
