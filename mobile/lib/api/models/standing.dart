// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'team_short.dart';

part 'standing.freezed.dart';
part 'standing.g.dart';

/// Строка таблицы §2.2: М, В, Н, П, МЗ, МП, РМ, О плюс форма и зона.
///
/// `zone` — код зоны; цвет и подпись клиент берёт из `/config/`, чтобы зоны менялись.
/// без релиза приложения (§2.2).
@Freezed()
abstract class Standing with _$Standing {
  const factory Standing({
    required int id,
    required TeamShort team,
    required int season,
    required int position,
    @JsonKey(name: 'position_change')
    int? positionChange,
    int? played,
    int? wins,
    int? draws,
    int? losses,
    @JsonKey(name: 'goals_for')
    int? goalsFor,
    @JsonKey(name: 'goals_against')
    int? goalsAgainst,
    @JsonKey(name: 'goal_difference')
    int? goalDifference,
    int? points,
    String? form,
    String? zone,
    @JsonKey(name: 'total_yellow_cards')
    int? totalYellowCards,
    @JsonKey(name: 'total_red_cards')
    int? totalRedCards,
  }) = _Standing;
  
  factory Standing.fromJson(Map<String, Object?> json) => _$StandingFromJson(json);
}
