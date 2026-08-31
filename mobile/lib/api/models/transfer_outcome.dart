// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'transfer_outcome.freezed.dart';
part 'transfer_outcome.g.dart';

/// Что вышло из правки состава: сколько трансферов, чего они стоили, что осталось.
///
/// Готовым числом из движка (`transfers.price_transfers`), а не пересчётом на клиенте:.
/// цена трансфера зависит от накопления по всей серии и от сыгранного Wildcard, и вторая.
/// формула разошлась бы с первой в первом же спорном туре.
@Freezed()
abstract class TransferOutcome with _$TransferOutcome {
  const factory TransferOutcome({
    required int transfers,
    required int cost,
    @JsonKey(name: 'free_left')
    required int freeLeft,
  }) = _TransferOutcome;
  
  factory TransferOutcome.fromJson(Map<String, Object?> json) => _$TransferOutcomeFromJson(json);
}
