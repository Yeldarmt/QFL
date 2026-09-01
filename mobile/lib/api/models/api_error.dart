// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'api_error.freezed.dart';
part 'api_error.g.dart';

@Freezed()
abstract class ApiError with _$ApiError {
  const factory ApiError({
    /// Машинный код отказа: по нему клиент выбирает подпись из локалей.
    required String code,

    /// Пояснение для разработчика и админки. Пользователю не показывается: текст русский, а интерфейс по умолчанию казахский.
    required String detail,

    /// Сообщения по полям, если отказ относится к полям запроса.
    required Map<String, List<String>>? fields,
  }) = _ApiError;
  
  factory ApiError.fromJson(Map<String, Object?> json) => _$ApiErrorFromJson(json);
}
