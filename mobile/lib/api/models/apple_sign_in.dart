// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'apple_sign_in.freezed.dart';
part 'apple_sign_in.g.dart';

/// Вход через Apple: identity-токен, полученный приложением от iOS.
@Freezed()
abstract class AppleSignIn with _$AppleSignIn {
  const factory AppleSignIn({
    /// Identity-токен Apple Sign In. Проверяется по публичным ключам Apple.
    @JsonKey(name: 'identity_token')
    required String identityToken,
  }) = _AppleSignIn;
  
  factory AppleSignIn.fromJson(Map<String, Object?> json) => _$AppleSignInFromJson(json);
}
