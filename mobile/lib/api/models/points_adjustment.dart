// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'points_adjustment.freezed.dart';
part 'points_adjustment.g.dart';

/// Ручная корректировка очков в расшифровке тура (§4.3).
///
/// Показывается пользователю, а не прячется в итоге, по той же причине, по которой §4.3.
/// вообще требует расшифровки: сумма видимых строк обязана сходиться с итогом. Молчаливая.
/// разница выглядела бы багом движка ровно в тот момент, когда движок как раз поправили.
///
/// `code`, а не `rule_code`: правилом начисления корректировка не является, в `ScoringRules`.
/// её нет, и искать её там не нужно. Подпись клиент берёт из ARB по этому коду.
///
/// Комментария администратора здесь нет намеренно — он написан по-русски и остаётся.
/// внутренним (решение kickoff этапа 6).
@Freezed()
abstract class PointsAdjustment with _$PointsAdjustment {
  const factory PointsAdjustment({
    required String code,
    required int points,
  }) = _PointsAdjustment;
  
  factory PointsAdjustment.fromJson(Map<String, Object?> json) => _$PointsAdjustmentFromJson(json);
}
