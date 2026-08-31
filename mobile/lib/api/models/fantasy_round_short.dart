// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'fantasy_round_status_enum.dart';

part 'fantasy_round_short.freezed.dart';
part 'fantasy_round_short.g.dart';

/// Тур серии там, где он вложен: номер, дедлайн, статус очков.
@Freezed()
abstract class FantasyRoundShort with _$FantasyRoundShort {
  const factory FantasyRoundShort({
    required int id,
    required int round,
    @JsonKey(name: 'deadline_at')
    required DateTime deadlineAt,
    FantasyRoundStatusEnum? status,
  }) = _FantasyRoundShort;
  
  factory FantasyRoundShort.fromJson(Map<String, Object?> json) => _$FantasyRoundShortFromJson(json);
}
