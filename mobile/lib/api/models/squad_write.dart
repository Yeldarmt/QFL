// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'squad_write.freezed.dart';
part 'squad_write.g.dart';

/// Тело правки состава (§6.3).
///
/// Длины закреплены здесь, хотя те же числа проверяет `lineup.set_squad`. Дублирование.
/// осознанное и разное по смыслу: сериализатор описывает ФОРМУ запроса в контракте, из.
/// которой генерируется Dart-клиент, а движок держит ПРАВИЛО игры — его зовут и админка, и.
/// задачи, и команды управления. Совпадение чисел охраняется тестом, а не договорённостью.
///
/// Идентификатора команды в теле нет и быть не может: команда берётся от токена (инвариант.
/// входа 1). Лишний ключ DRF отбрасывает молча — это и есть критерий приёмки «чужой.
/// `team_id` не действует».
@Freezed()
abstract class SquadWrite with _$SquadWrite {
  const factory SquadWrite({
    required List<int> starters,
    required List<int> bench,
    required int captain,
    @JsonKey(name: 'vice_captain')
    required int viceCaptain,
  }) = _SquadWrite;
  
  factory SquadWrite.fromJson(Map<String, Object?> json) => _$SquadWriteFromJson(json);
}
