// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'round.freezed.dart';
part 'round.g.dart';

/// Тур: §2.1 требует список туров с текущим по умолчанию.
@Freezed()
abstract class Round with _$Round {
  const factory Round({
    required int round,
    required int matches,
    @JsonKey(name: 'first_kickoff_at')
    required DateTime? firstKickoffAt,
    @JsonKey(name: 'last_kickoff_at')
    required DateTime? lastKickoffAt,
    required int finished,
    @JsonKey(name: 'is_current')
    required bool isCurrent,
  }) = _Round;
  
  factory Round.fromJson(Map<String, Object?> json) => _$RoundFromJson(json);
}
