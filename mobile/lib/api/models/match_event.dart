// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'event_type_enum.dart';

part 'match_event.freezed.dart';
part 'match_event.g.dart';

/// Событие матча.
///
/// `is_voided` отдаётся клиенту намеренно: отменённое после VAR событие не удаляется,.
/// и приложение должно уметь показать, что гол отменён (§4.3).
@Freezed()
abstract class MatchEvent with _$MatchEvent {
  const factory MatchEvent({
    required int id,
    @JsonKey(name: 'event_type')
    required EventTypeEnum eventType,
    required int minute,
    required int team,
    required int player,
    int? half,
    @JsonKey(name: 'assist_player')
    int? assistPlayer,
    @JsonKey(name: 'related_player')
    int? relatedPlayer,
    @JsonKey(name: 'is_voided')
    bool? isVoided,
  }) = _MatchEvent;
  
  factory MatchEvent.fromJson(Map<String, Object?> json) => _$MatchEventFromJson(json);
}
