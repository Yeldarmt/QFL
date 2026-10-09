// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'fixture_difficulty_level.dart';
import 'standing_zone.dart';
import 'tournament.dart';

part 'config.freezed.dart';
part 'config.g.dart';

@Freezed()
abstract class Config with _$Config {
  const factory Config({
    @JsonKey(name: 'min_app_version')
    required String minAppVersion,
    @JsonKey(name: 'store_url_ios')
    required String storeUrlIos,
    @JsonKey(name: 'store_url_android')
    required String storeUrlAndroid,
    @JsonKey(name: 'club_logos_enabled')
    required bool clubLogosEnabled,
    @JsonKey(name: 'player_photos_enabled')
    required bool playerPhotosEnabled,
    @JsonKey(name: 'club_kit_images_enabled')
    required bool clubKitImagesEnabled,
    @JsonKey(name: 'apple_sign_in_enabled')
    required bool appleSignInEnabled,
    @JsonKey(name: 'telegram_client_id')
    required String telegramClientId,
    @JsonKey(name: 'telegram_sign_in_platforms')
    required List<String> telegramSignInPlatforms,
    required List<String> languages,
    @JsonKey(name: 'default_language')
    required String defaultLanguage,
    required String timezone,
    required Tournament? tournament,
    @JsonKey(name: 'current_season')
    required int? currentSeason,
    @JsonKey(name: 'current_round')
    required int? currentRound,
    @JsonKey(name: 'rounds_total')
    required int? roundsTotal,
    @JsonKey(name: 'standing_zones')
    required List<StandingZone> standingZones,
    @JsonKey(name: 'fixture_difficulty')
    required List<FixtureDifficultyLevel> fixtureDifficulty,
  }) = _Config;
  
  factory Config.fromJson(Map<String, Object?> json) => _$ConfigFromJson(json);
}
