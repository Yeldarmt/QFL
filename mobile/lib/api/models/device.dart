// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'language_enum.dart';
import 'platform_enum.dart';

part 'device.freezed.dart';
part 'device.g.dart';

/// Ответ: то же, что прислали, плюс то, что об устройстве знает только бэкенд.
@Freezed()
abstract class Device with _$Device {
  const factory Device({
    required int id,
    @JsonKey(name: 'push_token')
    required String pushToken,
    required PlatformEnum platform,
    @JsonKey(name: 'is_active')
    required bool isActive,

    /// Привязано ли устройство к аккаунту. Пуши фэнтези шлются только привязанным.
    @JsonKey(name: 'is_linked_to_account')
    required bool isLinkedToAccount,
    @JsonKey(name: 'app_version')
    String? appVersion,
    LanguageEnum? language,
    String? timezone,
    @JsonKey(name: 'quiet_hours_start')
    String? quietHoursStart,
    @JsonKey(name: 'quiet_hours_end')
    String? quietHoursEnd,

    /// Тумблеры категорий (§2.4). Присланные ключи сливаются с сохранёнными; отсутствующий ключ означает «включено».
    @JsonKey(name: 'push_settings')
    Map<String, bool>? pushSettings,

    /// Любимый клуб ГОСТЯ — для голов клуба без аккаунта (§2.4, §4.5). У устройства с аккаунтом не используется: там любимый клуб берётся из профиля.
    @JsonKey(name: 'favorite_team')
    int? favoriteTeam,
  }) = _Device;
  
  factory Device.fromJson(Map<String, Object?> json) => _$DeviceFromJson(json);
}
