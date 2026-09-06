// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'device_token.freezed.dart';
part 'device_token.g.dart';

/// Только push-токен — тело отвязки устройства при выходе из аккаунта.
///
/// Токен в теле, а не в пути: путь запроса попадает в логи nginx и в трейсы Sentry, то есть.
/// токен в URL противоречил бы политике PII, которую вводит этот же этап (`config/sentry.py`).
@Freezed()
abstract class DeviceToken with _$DeviceToken {
  const factory DeviceToken({
    @JsonKey(name: 'push_token')
    required String pushToken,
  }) = _DeviceToken;
  
  factory DeviceToken.fromJson(Map<String, Object?> json) => _$DeviceTokenFromJson(json);
}
