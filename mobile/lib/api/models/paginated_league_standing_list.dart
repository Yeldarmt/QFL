// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'league_standing.dart';

part 'paginated_league_standing_list.freezed.dart';
part 'paginated_league_standing_list.g.dart';

@Freezed()
abstract class PaginatedLeagueStandingList with _$PaginatedLeagueStandingList {
  const factory PaginatedLeagueStandingList({
    required int count,
    required List<LeagueStanding> results,
    String? next,
    String? previous,
  }) = _PaginatedLeagueStandingList;
  
  factory PaginatedLeagueStandingList.fromJson(Map<String, Object?> json) => _$PaginatedLeagueStandingListFromJson(json);
}
