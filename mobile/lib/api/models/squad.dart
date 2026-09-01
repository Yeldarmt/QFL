// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'squad_player.dart';

part 'squad.freezed.dart';
part 'squad.g.dart';

/// Состав тура вместе с признаком «на этот тур состав ещё не выставляли».
@Freezed()
abstract class Squad with _$Squad {
  const factory Squad({
    required List<SquadPlayer> rows,

    /// Состав показан из прошлого тура: этот тур его унаследует, если не править.
    @JsonKey(name: 'is_inherited')
    required bool isInherited,
  }) = _Squad;
  
  factory Squad.fromJson(Map<String, Object?> json) => _$SquadFromJson(json);
}
