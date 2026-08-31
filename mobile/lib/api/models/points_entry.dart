// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'player_short.dart';

part 'points_entry.freezed.dart';
part 'points_entry.g.dart';

/// Одно начисление: правило, игрок, матч, отменённость (§4.3).
///
/// `rule_code` — машинный код, а не подпись: текст правила клиент берёт из ARB (§6.1), и.
/// русская строка в ответе означала бы русский интерфейс в казахском приложении.
///
/// Матч — идентификатором: сами матчи едут списком рядом, каждый по разу.
@Freezed()
abstract class PointsEntry with _$PointsEntry {
  const factory PointsEntry({
    required int id,
    required PlayerShort player,
    required int match,
    @JsonKey(name: 'rule_code')
    required String ruleCode,
    required int points,
    int? event,
    @JsonKey(name: 'is_voided')
    bool? isVoided,
  }) = _PointsEntry;
  
  factory PointsEntry.fromJson(Map<String, Object?> json) => _$PointsEntryFromJson(json);
}
