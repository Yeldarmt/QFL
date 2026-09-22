// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'team_short.freezed.dart';
part 'team_short.g.dart';

/// Клуб в списках матчей и таблице: минимум для карточки.
@Freezed()
abstract class TeamShort with _$TeamShort {
  const factory TeamShort({
    required int id,
    required String name,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    @JsonKey(name: 'logo_url')
    required String logoUrl,
    @JsonKey(name: 'kit_primary_color')
    required String kitPrimaryColor,
    @JsonKey(name: 'kit_secondary_color')
    required String kitSecondaryColor,
    @JsonKey(name: 'kit_image_url')
    required String kitImageUrl,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
    @JsonKey(name: 'short_name')
    String? shortName,
    @JsonKey(name: 'primary_color')
    String? primaryColor,
  }) = _TeamShort;
  
  factory TeamShort.fromJson(Map<String, Object?> json) => _$TeamShortFromJson(json);
}
