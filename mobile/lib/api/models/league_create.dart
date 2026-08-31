// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'league_create.freezed.dart';
part 'league_create.g.dart';

/// Тело создания мини-лиги: только имя.
///
/// Серия телом не спрашивается по той же причине, что и при создании команды: лига.
/// заводится в той серии, в которую играют сейчас, иначе клиент получил бы право завести.
/// её в черновой или завершённой.
@Freezed()
abstract class LeagueCreate with _$LeagueCreate {
  const factory LeagueCreate({
    required String name,
  }) = _LeagueCreate;
  
  factory LeagueCreate.fromJson(Map<String, Object?> json) => _$LeagueCreateFromJson(json);
}
