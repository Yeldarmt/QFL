// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'player_season_stats.freezed.dart';
part 'player_season_stats.g.dart';

/// Статистика сезона для карточки игрока (§2.3).
///
/// Минуты выведены из замен — источник их не отдаёт (docs/data-audit.md, поле 3).
@Freezed()
abstract class PlayerSeasonStats with _$PlayerSeasonStats {
  const factory PlayerSeasonStats({
    required int season,
    int? appearances,
    int? starts,
    @JsonKey(name: 'minutes_played')
    int? minutesPlayed,
    int? goals,
    int? assists,
    @JsonKey(name: 'penalties_scored')
    int? penaltiesScored,
    @JsonKey(name: 'yellow_cards')
    int? yellowCards,
    @JsonKey(name: 'red_cards')
    int? redCards,
    @JsonKey(name: 'clean_sheets')
    int? cleanSheets,
    @JsonKey(name: 'goals_conceded')
    int? goalsConceded,
    @JsonKey(name: 'computed_at')
    DateTime? computedAt,
  }) = _PlayerSeasonStats;
  
  factory PlayerSeasonStats.fromJson(Map<String, Object?> json) => _$PlayerSeasonStatsFromJson(json);
}
