// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'fantasy_phase.dart';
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

    /// Отдаёт ли активный источник травмы (§5.1) — этим читается пустая готовность игрока.
    ///
    /// Флаг живёт в серии, а не в строке прайс-листа, и это решение о форме контракта.
    /// (kickoff этапа 5 недели 8): свойство это источника, а не игрока, а конверт вокруг.
    /// голого массива прайс-листа был бы ломающим изменением, то есть `/api/v2` (§11) ради.
    /// одного булева. Серию клиент тянет всегда — на ней уже висит `wildcard_available`.
    ///
    /// При `false` пустая `availability` означает «мы не знаем», при `true` — «сведений о.
    /// травме нет». Разница стоит пользователю очков тура: источник КФФ травм не отдаёт.
    /// вовсе, и его молчание, показанное как здоровье, поставило бы в состав игрока, о.
    /// котором система не знает ничего.
    @JsonKey(name: 'injuries_supported')
    required bool injuriesSupported,
    @JsonKey(name: 'current_round')
    required FantasyRoundShort? currentRound,
    required List<FantasyRoundShort> rounds,
    required List<FantasyPhase> phases,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
    FantasySeriesStatusEnum? status,
  }) = _FantasySeries;
  
  factory FantasySeries.fromJson(Map<String, Object?> json) => _$FantasySeriesFromJson(json);
}
