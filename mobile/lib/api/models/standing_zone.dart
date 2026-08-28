// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'standing_zone.freezed.dart';
part 'standing_zone.g.dart';

@Freezed()
abstract class StandingZone with _$StandingZone {
  const factory StandingZone({
    required String code,
    required String name,
    @JsonKey(name: 'name_kk')
    required String nameKk,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    required String color,
    @JsonKey(name: 'position_from')
    required int positionFrom,
    @JsonKey(name: 'position_to')
    required int positionTo,
    @JsonKey(name: 'name_en')
    String? nameEn,
  }) = _StandingZone;
  
  factory StandingZone.fromJson(Map<String, Object?> json) => _$StandingZoneFromJson(json);
}
