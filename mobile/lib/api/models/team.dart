// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'stadium.dart';

part 'team.freezed.dart';
part 'team.g.dart';

/// Ссылка на логотип, погашенная флагом.
///
/// Флаг `club_logos_enabled` должен именно УБИРАТЬ ссылку из ответа, а не советовать.
/// клиенту её не показывать: иначе перед публикацией в сторах логотипы остались бы.
/// доступны любому, кто дёрнет API напрямую (§5.2).
@Freezed()
abstract class Team with _$Team {
  const factory Team({
    required int id,
    required String name,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    required String city,
    @JsonKey(name: 'logo_url')
    required String logoUrl,
    @JsonKey(name: 'kit_primary_color')
    required String kitPrimaryColor,
    @JsonKey(name: 'kit_secondary_color')
    required String kitSecondaryColor,
    @JsonKey(name: 'kit_image_url')
    required String kitImageUrl,
    required Stadium? stadium,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
    @JsonKey(name: 'short_name')
    String? shortName,
    @JsonKey(name: 'city_kk')
    String? cityKk,
    @JsonKey(name: 'primary_color')
    String? primaryColor,
    @JsonKey(name: 'secondary_color')
    String? secondaryColor,
    @JsonKey(name: 'accent_color')
    String? accentColor,
    @JsonKey(name: 'founded_year')
    int? foundedYear,
    String? website,
  }) = _Team;
  
  factory Team.fromJson(Map<String, Object?> json) => _$TeamFromJson(json);
}
