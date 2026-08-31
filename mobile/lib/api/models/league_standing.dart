// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'team_ref.dart';

part 'league_standing.freezed.dart';
part 'league_standing.g.dart';

/// Строка таблицы лиги (§4.4): место, изменение за тур, очки за тур, всего.
///
/// Строка — это команда с посчитанными в запросе полями, поэтому `source="*"`: ссылка на.
/// команду собирается из той же строки, а не отдельным объектом.
@Freezed()
abstract class LeagueStanding with _$LeagueStanding {
  const factory LeagueStanding({
    required TeamRef team,
    required int place,
    @JsonKey(name: 'place_change')
    required int? placeChange,

    /// Очки за последний тур серии, по которому есть итоги.
    @JsonKey(name: 'round_points')
    required int roundPoints,

    /// Очки за всю серию.
    required int total,
  }) = _LeagueStanding;
  
  factory LeagueStanding.fromJson(Map<String, Object?> json) => _$LeagueStandingFromJson(json);
}
