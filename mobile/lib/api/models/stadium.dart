// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'field_type_enum.dart';

part 'stadium.freezed.dart';
part 'stadium.g.dart';

@Freezed()
abstract class Stadium with _$Stadium {
  const factory Stadium({
    required int id,
    required String name,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    required String city,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
    @JsonKey(name: 'city_kk')
    String? cityKk,
    int? capacity,
    @JsonKey(name: 'field_type')
    FieldTypeEnum? fieldType,
    String? address,
  }) = _Stadium;
  
  factory Stadium.fromJson(Map<String, Object?> json) => _$StadiumFromJson(json);
}
