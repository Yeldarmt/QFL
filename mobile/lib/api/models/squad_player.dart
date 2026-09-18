// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'player_short.dart';
import 'team_short.dart';

part 'squad_player.freezed.dart';
part 'squad_player.g.dart';

/// Игрок в составе на тур: место, порядок автозамены, повязка и клуб серии.
///
/// Клуб здесь не для подписи, а для формы: по нему карточка на поле красится в цвета клуба.
/// (§4.1, раскладка FPL). Он замороженный, серии — тот же, по которому проверен лимит «три из.
/// одного клуба», а не текущий из справочника (разбор — в докстроке `teams.SquadRow`).
/// `null` законен: игрок, которого справочник оставил без клуба, выходит на поле нейтральным.
@Freezed()
abstract class SquadPlayer with _$SquadPlayer {
  const factory SquadPlayer({
    required PlayerShort player,
    required TeamShort? club,
    @JsonKey(name: 'is_starter')
    required bool isStarter,
    @JsonKey(name: 'bench_order')
    required int? benchOrder,
    @JsonKey(name: 'is_captain')
    required bool isCaptain,
    @JsonKey(name: 'is_vice_captain')
    required bool isViceCaptain,
  }) = _SquadPlayer;
  
  factory SquadPlayer.fromJson(Map<String, Object?> json) => _$SquadPlayerFromJson(json);
}
