// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'match_list.dart';

part 'paginated_match_list_list.freezed.dart';
part 'paginated_match_list_list.g.dart';

@Freezed()
abstract class PaginatedMatchListList with _$PaginatedMatchListList {
  const factory PaginatedMatchListList({
    required List<MatchList> results,
    String? next,
    String? previous,
  }) = _PaginatedMatchListList;
  
  factory PaginatedMatchListList.fromJson(Map<String, Object?> json) => _$PaginatedMatchListListFromJson(json);
}
