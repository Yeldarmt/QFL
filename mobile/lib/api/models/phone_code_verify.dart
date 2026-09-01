// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'phone_code_verify.freezed.dart';
part 'phone_code_verify.g.dart';

/// Проверка кода.
@Freezed()
abstract class PhoneCodeVerify with _$PhoneCodeVerify {
  const factory PhoneCodeVerify({
    required String phone,
    required String code,
  }) = _PhoneCodeVerify;
  
  factory PhoneCodeVerify.fromJson(Map<String, Object?> json) => _$PhoneCodeVerifyFromJson(json);
}
