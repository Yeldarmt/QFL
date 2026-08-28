// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'position_enum.dart';

part 'lineup_slot.freezed.dart';
part 'lineup_slot.g.dart';

@Freezed()
abstract class LineupSlot with _$LineupSlot {
  const factory LineupSlot({
    required int id,
    required int team,
    required int player,
    @JsonKey(name: 'jersey_number')
    required int jerseyNumber,
    required PositionEnum position,
    @JsonKey(name: 'is_starter')
    required bool isStarter,
    @JsonKey(name: 'field_position')
    String? fieldPosition,
    @JsonKey(name: 'is_captain')
    bool? isCaptain,
  }) = _LineupSlot;
  
  factory LineupSlot.fromJson(Map<String, Object?> json) => _$LineupSlotFromJson(json);
}
