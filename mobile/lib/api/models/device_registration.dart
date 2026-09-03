// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'language_enum.dart';
import 'platform_enum.dart';

part 'device_registration.freezed.dart';
part 'device_registration.g.dart';

/// Тело запроса регистрации: только то, что присылает приложение.
@Freezed()
abstract class DeviceRegistration with _$DeviceRegistration {
  const factory DeviceRegistration({
    @JsonKey(name: 'push_token')
    required String pushToken,
    required PlatformEnum platform,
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
  }) = _DeviceRegistration;
  
  factory DeviceRegistration.fromJson(Map<String, Object?> json) => _$DeviceRegistrationFromJson(json);
}
