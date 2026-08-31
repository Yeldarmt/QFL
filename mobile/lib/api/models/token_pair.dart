// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'token_pair.freezed.dart';
part 'token_pair.g.dart';

/// Пара токенов. `access` живёт минуты, `refresh` — месяцы (см. `SIMPLE_JWT`).
@Freezed()
abstract class TokenPair with _$TokenPair {
  const factory TokenPair({
    required String access,
    required String refresh,
  }) = _TokenPair;
  
  factory TokenPair.fromJson(Map<String, Object?> json) => _$TokenPairFromJson(json);
}
