// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'player.dart';

part 'paginated_player_list.freezed.dart';
part 'paginated_player_list.g.dart';

@Freezed()
abstract class PaginatedPlayerList with _$PaginatedPlayerList {
  const factory PaginatedPlayerList({
    required List<Player> results,
    String? next,
    String? previous,
  }) = _PaginatedPlayerList;
  
  factory PaginatedPlayerList.fromJson(Map<String, Object?> json) => _$PaginatedPlayerListFromJson(json);
}
