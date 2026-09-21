// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'position_enum.dart';
import 'team_short.dart';

part 'player.freezed.dart';
part 'player.g.dart';

/// Игрок: профиль целиком (карточка §2.3 и состав клуба).
@Freezed()
abstract class Player with _$Player {
  const factory Player({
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
  }) = _Player;
  
  factory Player.fromJson(Map<String, Object?> json) => _$PlayerFromJson(json);
}
