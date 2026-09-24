// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'fixture_difficulty_level.freezed.dart';
part 'fixture_difficulty_level.g.dart';

/// Уровень шкалы сложности: число, цвет и подпись — то, чем клиент красит плашку.
///
/// Диапазона мест в ответе нет намеренно: место в уровень переводит бэкенд (`difficulty.py`),.
/// и клиент, получивший пороги, мог бы посчитать сложность вторым способом — ровно то, от.
/// чего этап и уходил, сводя три экрана к одному источнику. Подпись отдаётся тремя языками,.
/// как везде: смена языка в офлайне иначе покажет старое слово (§3.4).
@Freezed()
abstract class FixtureDifficultyLevel with _$FixtureDifficultyLevel {
  const factory FixtureDifficultyLevel({
    required int level,
    required String name,
    @JsonKey(name: 'name_kk')
    required String nameKk,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    required String color,
    @JsonKey(name: 'name_en')
    String? nameEn,
  }) = _FixtureDifficultyLevel;
  
  factory FixtureDifficultyLevel.fromJson(Map<String, Object?> json) => _$FixtureDifficultyLevelFromJson(json);
}
