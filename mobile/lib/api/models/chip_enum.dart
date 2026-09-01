// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

/// * `triple_captain` - Тройной капитан.
/// * `bench_boost` - Скамейка в дело.
/// * `wildcard` - Wildcard.
@JsonEnum()
enum ChipEnum {
  @JsonValue('triple_captain')
  tripleCaptain('triple_captain'),
  @JsonValue('bench_boost')
  benchBoost('bench_boost'),
  @JsonValue('wildcard')
  wildcard('wildcard'),
  /// Default value for all unparsed values, allows backward compatibility when adding new values on the backend.
  $unknown(null);

  const ChipEnum(this.json);

  factory ChipEnum.fromJson(String json) => values.firstWhere(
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
  static List<ChipEnum> get $valuesDefined => values.where((value) => value != $unknown).toList();
}
