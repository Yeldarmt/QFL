// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'telegram_sign_in.freezed.dart';
part 'telegram_sign_in.g.dart';

/// Вход через Telegram: ID-токен, полученный приложением от нативного SDK.
@Freezed()
abstract class TelegramSignIn with _$TelegramSignIn {
  const factory TelegramSignIn({
    /// ID-токен Telegram Login. Проверяется по публичным ключам Telegram.
    @JsonKey(name: 'id_token')
    required String idToken,
  }) = _TelegramSignIn;
  
  factory TelegramSignIn.fromJson(Map<String, Object?> json) => _$TelegramSignInFromJson(json);
}
