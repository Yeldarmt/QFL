// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'player_short.dart';

part 'squad_player.freezed.dart';
part 'squad_player.g.dart';

/// Игрок в составе на тур: место, порядок автозамены, повязка.
@Freezed()
abstract class SquadPlayer with _$SquadPlayer {
  const factory SquadPlayer({
    required PlayerShort player,
    @JsonKey(name: 'is_starter')
    required bool isStarter,
    @JsonKey(name: 'bench_order')
    int? benchOrder,
    @JsonKey(name: 'is_captain')
    bool? isCaptain,
    @JsonKey(name: 'is_vice_captain')
    bool? isViceCaptain,
  }) = _SquadPlayer;
  
  factory SquadPlayer.fromJson(Map<String, Object?> json) => _$SquadPlayerFromJson(json);
}
