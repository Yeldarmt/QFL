// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

/// * `manual` - Отметка администратора.
/// * `derived` - Выведено из протокола.
/// * `source` - Сведения источника.
@JsonEnum()
enum AvailabilityOriginEnum {
  @JsonValue('manual')
  manual('manual'),
  @JsonValue('derived')
  derived('derived'),
  @JsonValue('source')
  source('source'),
  /// Default value for all unparsed values, allows backward compatibility when adding new values on the backend.
  $unknown(null);

  const AvailabilityOriginEnum(this.json);

  factory AvailabilityOriginEnum.fromJson(String json) => values.firstWhere(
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
  static List<AvailabilityOriginEnum> get $valuesDefined => values.where((value) => value != $unknown).toList();
}
