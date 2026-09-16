// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

/// * `fit` - Готов.
/// * `doubtful` - Под вопросом.
/// * `injured` - Травма.
/// * `suspended` - Дисквалификация.
@JsonEnum()
enum AvailabilityStatusEnum {
  @JsonValue('fit')
  fit('fit'),
  @JsonValue('doubtful')
  doubtful('doubtful'),
  @JsonValue('injured')
  injured('injured'),
  @JsonValue('suspended')
  suspended('suspended'),
  /// Default value for all unparsed values, allows backward compatibility when adding new values on the backend.
  $unknown(null);

  const AvailabilityStatusEnum(this.json);

  factory AvailabilityStatusEnum.fromJson(String json) => values.firstWhere(
        (e) => e.json == json,
        orElse: () => $unknown,
      );

  final String? json;
  String toJson() {
    final value = json;
    if (value == null) {
      throw StateError('Cannot convert enum value with null JSON representation to String. '
          'This usually happens for \$unknown or @JsonValue(null) entries.');
    }
    return value as String;
  }

  @override
  String toString() => json?.toString() ?? super.toString();
  /// Returns all defined enum values excluding the $unknown value.
  static List<AvailabilityStatusEnum> get $valuesDefined => values.where((value) => value != $unknown).toList();
}
