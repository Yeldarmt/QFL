// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'status_enum.dart';
import 'team_short.dart';

part 'match_list.freezed.dart';
part 'match_list.g.dart';

/// Матч в списке: всё для карточки §2.1 без вложенных составов.
@Freezed()
abstract class MatchList with _$MatchList {
  const factory MatchList({
    required int id,
    required int tournament,
    required int season,
    required int round,
    @JsonKey(name: 'home_team')
    required TeamShort homeTeam,
    @JsonKey(name: 'away_team')
    required TeamShort awayTeam,
    @JsonKey(name: 'is_live')
    required bool isLive,
    @JsonKey(name: 'stage_name')
    String? stageName,
    @JsonKey(name: 'kickoff_at')
    DateTime? kickoffAt,
    @JsonKey(name: 'is_schedule_tentative')
    bool? isScheduleTentative,
    StatusEnum? status,
    int? minute,
    int? half,
    @JsonKey(name: 'live_phase')
    String? livePhase,
    @JsonKey(name: 'home_score')
    int? homeScore,
    @JsonKey(name: 'away_score')
    int? awayScore,
    @JsonKey(name: 'home_penalty_score')
    int? homePenaltyScore,
    @JsonKey(name: 'away_penalty_score')
    int? awayPenaltyScore,
    int? attendance,
  }) = _MatchList;
  
  factory MatchList.fromJson(Map<String, Object?> json) => _$MatchListFromJson(json);
}
