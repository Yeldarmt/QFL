// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'token_refresh_request.freezed.dart';
part 'token_refresh_request.g.dart';

/// Обновление пары: на вход только `refresh`.
///
/// Своим типом, а не сериализатором `simplejwt`: у того `access` объявлен полем ответа.
/// (`read_only`), но остаётся в списке обязательных, и генератор Dart-клиента — который.
/// `readOnly` не читает — потребовал бы присылать `access`, чтобы обновить `access`.
@Freezed()
abstract class TokenRefreshRequest with _$TokenRefreshRequest {
  const factory TokenRefreshRequest({
    required String refresh,
  }) = _TokenRefreshRequest;
  
  factory TokenRefreshRequest.fromJson(Map<String, Object?> json) => _$TokenRefreshRequestFromJson(json);
}
