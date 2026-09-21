// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

/// * `shield` - Щит.
/// * `ball` - Мяч.
/// * `star` - Звезда.
/// * `flame` - Пламя.
/// * `bolt` - Молния.
/// * `mountain` - Гора.
/// * `leopard` - Барс.
/// * `anchor` - Якорь.
/// * `sun` - Солнце.
/// * `diamond` - Алмаз.
@JsonEnum()
enum EmblemSymbolEnum {
  @JsonValue('shield')
  shield('shield'),
  @JsonValue('ball')
  ball('ball'),
  @JsonValue('star')
  star('star'),
  @JsonValue('flame')
  flame('flame'),
  @JsonValue('bolt')
  bolt('bolt'),
  @JsonValue('mountain')
  mountain('mountain'),
  @JsonValue('leopard')
  leopard('leopard'),
  @JsonValue('anchor')
  anchor('anchor'),
  @JsonValue('sun')
  sun('sun'),
  @JsonValue('diamond')
  diamond('diamond'),
  /// Default value for all unparsed values, allows backward compatibility when adding new values on the backend.
  $unknown(null);

  const EmblemSymbolEnum(this.json);

  factory EmblemSymbolEnum.fromJson(String json) => values.firstWhere(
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
  static List<EmblemSymbolEnum> get $valuesDefined => values.where((value) => value != $unknown).toList();
}
