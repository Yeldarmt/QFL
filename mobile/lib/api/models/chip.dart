// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'chip_enum.dart';

part 'chip.freezed.dart';
part 'chip.g.dart';

/// Тело включения фишки (§4.1). Снятие — `DELETE` того же пути, без тела.
@Freezed()
abstract class Chip with _$Chip {
  const factory Chip({
    required ChipEnum chip,
  }) = _Chip;
  
  factory Chip.fromJson(Map<String, Object?> json) => _$ChipFromJson(json);
}
