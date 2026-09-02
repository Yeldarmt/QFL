// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'fantasy_round_short.dart';
import 'fantasy_series_status_enum.dart';

part 'fantasy_series.freezed.dart';
part 'fantasy_series.g.dart';

/// Серия целиком: витрина, обратный отсчёт и доступность Wildcard в одном ответе.
///
/// Текущий тур вложен, а не вынесен отдельным запросом: обратный отсчёт до дедлайна нужен.
/// каждому экрану фэнтези (§8), и второй поход в сеть ради двух полей на слабой сети (§3.2).
/// заметен.
@Freezed()
abstract class FantasySeries with _$FantasySeries {
  const factory FantasySeries({
    required int id,
    required String name,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    required int season,
    @JsonKey(name: 'start_round')
    required int startRound,
    @JsonKey(name: 'end_round')
    required int endRound,
    required String budget,

    /// Даёт ли серия Wildcard (§4.1: длиннее восьми туров) — по числу созданных туров.
    @JsonKey(name: 'wildcard_available')
    required bool wildcardAvailable,
    @JsonKey(name: 'current_round')
    required FantasyRoundShort? currentRound,
    required List<FantasyRoundShort> rounds,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
    FantasySeriesStatusEnum? status,
  }) = _FantasySeries;
  
  factory FantasySeries.fromJson(Map<String, Object?> json) => _$FantasySeriesFromJson(json);
}
