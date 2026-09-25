// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'club_side.dart';
import 'outcome_enum.dart';

part 'club_meeting.freezed.dart';
part 'club_meeting.g.dart';

/// Встреча двух клубов в туре.
///
/// `match` едет с парой, потому что с экрана битвы человек идёт смотреть саму игру: это тот.
/// же матч календаря, и искать его клиенту по двум клубам не из чего.
@Freezed()
abstract class ClubMeeting with _$ClubMeeting {
  const factory ClubMeeting({
    required int match,
    required ClubSide home,
    required ClubSide away,
    required OutcomeEnum outcome,
  }) = _ClubMeeting;
  
  factory ClubMeeting.fromJson(Map<String, Object?> json) => _$ClubMeetingFromJson(json);
}
