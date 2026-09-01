// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'tournament_kind_enum.dart';

part 'tournament.freezed.dart';
part 'tournament.g.dart';

/// Турнир. Отдаётся через `/config/`: клиенту нужно название лиги на своём языке,.
/// а больше его взять негде (§3.1).
@Freezed()
abstract class Tournament with _$Tournament {
  const factory Tournament({
    required int id,
    required String slug,
    required String name,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    TournamentKindEnum? kind,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
  }) = _Tournament;
  
  factory Tournament.fromJson(Map<String, Object?> json) => _$TournamentFromJson(json);
}
