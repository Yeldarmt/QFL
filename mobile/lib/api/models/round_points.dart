// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'chip_enum.dart';
import 'fantasy_round_short.dart';
import 'match_list.dart';
import 'points_adjustment.dart';
import 'points_entry.dart';
import 'reckoning.dart';
import 'squad.dart';
import 'team_ref.dart';

part 'round_points.freezed.dart';
part 'round_points.g.dart';

/// Расшифровка очков команды за тур (§6.3).
///
/// Итог тура (`points`, `transfer_cost`, `adjustment`, `total`, `rank`) приходит из.
/// `FantasyRoundScore` и может отсутствовать: строки нет, пока тур не пересчитывали ни разу.
/// `null` здесь честнее нуля — «ещё не считали» и «набрал ноль» для пользователя разные вещи.
@Freezed()
abstract class RoundPoints with _$RoundPoints {
  const factory RoundPoints({
    required FantasyRoundShort round,
    required TeamRef team,
    required Squad squad,
    required List<PointsEntry> entries,
    required List<MatchList> matches,
    required ChipEnum? chip,
    required int? points,
    @JsonKey(name: 'transfer_cost')
    required int? transferCost,
    required PointsAdjustment? adjustment,
    required int? total,
    required int? rank,
    required Reckoning? reckoning,
  }) = _RoundPoints;
  
  factory RoundPoints.fromJson(Map<String, Object?> json) => _$RoundPointsFromJson(json);
}
