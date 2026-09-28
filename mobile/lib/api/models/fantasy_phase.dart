// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'fantasy_phase.freezed.dart';
part 'fantasy_phase.g.dart';

/// Фаза рейтинга: имя и её края номерами туров.
///
/// Номера, а не идентификаторы туров: подпись фазы в переключателе — это имя месяца, а.
/// подсказка под ним — «туры 23–26», то есть ровно те числа, которыми тур зовут везде.
/// Идентификаторы клиенту не нужны ни для чего: фильтр таблицы берёт `id` самой фазы.
@Freezed()
abstract class FantasyPhase with _$FantasyPhase {
  const factory FantasyPhase({
    required int id,
    required String name,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    @JsonKey(name: 'first_round')
    required int firstRound,
    @JsonKey(name: 'last_round')
    required int lastRound,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
  }) = _FantasyPhase;
  
  factory FantasyPhase.fromJson(Map<String, Object?> json) => _$FantasyPhaseFromJson(json);
}
