// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'lineup_slot.dart';
import 'match_event.dart';
import 'player_short.dart';
import 'stadium.dart';
import 'status_enum.dart';
import 'team_short.dart';

part 'match_detail.freezed.dart';
part 'match_detail.g.dart';

/// Экран матча §2.1: таймлайн событий, составы, стадион, посещаемость.
///
/// `players` — справочник участников матча: события и заявки ссылаются на игрока.
/// идентификатором, а имя отдаётся один раз на игрока. Вложить имя в само событие значило.
/// бы прислать автора трёх голов трижды (на матч приходится порядка 17 событий при 14.
/// уникальных игроках и 44 заявках), а дозапрашивать имена поимённо — сорок запросов,.
/// ни один из которых не работает в офлайне (§3.4).
@Freezed()
abstract class MatchDetail with _$MatchDetail {
  const factory MatchDetail({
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
    required Stadium stadium,
    required List<MatchEvent> events,
    required List<LineupSlot> lineups,
    required List<PlayerShort> players,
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
    String? referee,
    @JsonKey(name: 'protocol_url')
    String? protocolUrl,
    @JsonKey(name: 'ticket_url')
    String? ticketUrl,
    @JsonKey(name: 'is_free_entry')
    bool? isFreeEntry,
    @JsonKey(name: 'home_formation')
    String? homeFormation,
    @JsonKey(name: 'away_formation')
    String? awayFormation,
    @JsonKey(name: 'home_coach')
    String? homeCoach,
    @JsonKey(name: 'away_coach')
    String? awayCoach,
    @JsonKey(name: 'home_kit_color')
    String? homeKitColor,
    @JsonKey(name: 'away_kit_color')
    String? awayKitColor,
  }) = _MatchDetail;
  
  factory MatchDetail.fromJson(Map<String, Object?> json) => _$MatchDetailFromJson(json);
}
