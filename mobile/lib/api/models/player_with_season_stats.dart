// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'player_season_stats.dart';
import 'position_enum.dart';
import 'team_short.dart';

part 'player_with_season_stats.freezed.dart';
part 'player_with_season_stats.g.dart';

/// Карточка игрока §2.3: профиль плюс статистика сезона.
///
/// Живёт здесь, а не рядом с `PlayerSerializer`: справочник о таблице ничего не знает,.
/// и обратный импорт замкнул бы приложения кольцом. Раньше статистику подмешивала вьюха.
/// руками, поэтому её не было ни в схеме, ни, значит, в сгенерированном клиенте —.
/// карточка игрока молча теряла бы то, ради чего её открывают.
@Freezed()
abstract class PlayerWithSeasonStats with _$PlayerWithSeasonStats {
  const factory PlayerWithSeasonStats({
    required int id,

    /// У игрока нет поля `name_ru` — русская форма и есть `full_name` из источника.
    required String name,
    @JsonKey(name: 'first_name')
    required String firstName,
    @JsonKey(name: 'last_name')
    required String lastName,
    required TeamShort team,
    required PositionEnum position,

    /// Гражданство на языке запроса, а не в том виде, в каком его отдал источник.
    ///
    /// Сырое значение приходит смесью языков («Казахстан», но «Ghana»), и в казахском.
    /// интерфейсе это выглядело бы случайным набором. Локализация здесь, а не на.
    /// клиенте: справочник стран — данные, и второй клиент (веб, неделя 7) получает их.
    /// готовыми.
    @JsonKey(name: 'country_name')
    required String countryName,
    @JsonKey(name: 'is_legionnaire')
    required bool isLegionnaire,
    @JsonKey(name: 'photo_url_avatar')
    required String photoUrlAvatar,
    @JsonKey(name: 'photo_url_large')
    required String photoUrlLarge,
    @JsonKey(name: 'season_stats')
    required List<PlayerSeasonStats> seasonStats,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
    @JsonKey(name: 'jersey_number')
    int? jerseyNumber,
    @JsonKey(name: 'country_code')
    String? countryCode,
    DateTime? birthday,
    @JsonKey(name: 'height_cm')
    int? heightCm,
    @JsonKey(name: 'weight_kg')
    int? weightKg,
  }) = _PlayerWithSeasonStats;
  
  factory PlayerWithSeasonStats.fromJson(Map<String, Object?> json) => _$PlayerWithSeasonStatsFromJson(json);
}
