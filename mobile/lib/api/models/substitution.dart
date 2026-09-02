// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'substitution.freezed.dart';
part 'substitution.g.dart';

/// Одна автозамена тура (§4.1): кто не вышел на поле и кто занял его место.
///
/// Поля названы `player_out`/`player_in`, а не `out`/`in`: из контракта генерируется.
/// Dart-клиент, а `in` в Dart — зарезервированное слово.
@Freezed()
abstract class Substitution with _$Substitution {
  const factory Substitution({
    @JsonKey(name: 'player_out')
    required int playerOut,
    @JsonKey(name: 'player_in')
    required int playerIn,
  }) = _Substitution;
  
  factory Substitution.fromJson(Map<String, Object?> json) => _$SubstitutionFromJson(json);
}
