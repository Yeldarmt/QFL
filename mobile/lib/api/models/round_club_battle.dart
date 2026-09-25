// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'club_meeting.dart';

part 'round_club_battle.freezed.dart';
part 'round_club_battle.g.dart';

/// Встречи клубов в туре — верх экрана битвы (неделя 12).
///
/// Тур номером, а не вложенным объектом: его пары клиент уже получил вместе с серией, и.
/// второй их копии экран не просил (та же граница, что у `RoundSummarySerializer`).
@Freezed()
abstract class RoundClubBattle with _$RoundClubBattle {
  const factory RoundClubBattle({
    required int round,
    @JsonKey(name: 'my_club')
    required int? myClub,

    /// Сколько сыгравших болельщиков нужно клубу, чтобы встреча состоялась.
    required int threshold,
    required List<ClubMeeting> meetings,
  }) = _RoundClubBattle;
  
  factory RoundClubBattle.fromJson(Map<String, Object?> json) => _$RoundClubBattleFromJson(json);
}
