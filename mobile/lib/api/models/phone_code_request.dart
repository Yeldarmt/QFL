// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'phone_code_request.freezed.dart';
part 'phone_code_request.g.dart';

/// Запрос кода на номер.
@Freezed()
abstract class PhoneCodeRequest with _$PhoneCodeRequest {
  const factory PhoneCodeRequest({
    /// Телефон в любом привычном виде.
    required String phone,
  }) = _PhoneCodeRequest;
  
  factory PhoneCodeRequest.fromJson(Map<String, Object?> json) => _$PhoneCodeRequestFromJson(json);
}
