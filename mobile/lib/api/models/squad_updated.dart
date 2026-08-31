// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'transfer_outcome.dart';

part 'squad_updated.freezed.dart';
part 'squad_updated.g.dart';

/// Ответ на правку состава: цена трансферов и остаток бюджета.
@Freezed()
abstract class SquadUpdated with _$SquadUpdated {
  const factory SquadUpdated({
    required TransferOutcome transfers,
    @JsonKey(name: 'budget_left')
    required String budgetLeft,
  }) = _SquadUpdated;
  
  factory SquadUpdated.fromJson(Map<String, Object?> json) => _$SquadUpdatedFromJson(json);
}
