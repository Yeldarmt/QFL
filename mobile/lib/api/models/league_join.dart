// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'league_join.freezed.dart';
part 'league_join.g.dart';

/// Тело вступления: код приглашения.
///
/// Длина не проверяется полем: код набирают руками, и «не тот код» и «код не той длины» —.
/// для человека одно и то же состояние, а разные ответы на них подсказывали бы перебору,.
/// какой длины код искать.
@Freezed()
abstract class LeagueJoin with _$LeagueJoin {
  const factory LeagueJoin({
    required String code,
  }) = _LeagueJoin;
  
  factory LeagueJoin.fromJson(Map<String, Object?> json) => _$LeagueJoinFromJson(json);
}
