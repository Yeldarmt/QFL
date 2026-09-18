// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'emblem_color_enum.dart';
import 'emblem_symbol_enum.dart';

part 'patched_team_profile.freezed.dart';
part 'patched_team_profile.g.dart';

/// Тело правки команды: имя и эмблема, любое поле по отдельности.
///
/// Отдельно от `TeamNameSerializer`, а не вместо него: создание команды остаётся именем.
/// (форма создания эмблемой не удлиняется, решение kickoff этапа 6 недели 9), и общее тело.
/// на два действия обещало бы выбор эмблемы там, где его нет.
///
/// Набор значений приходит клиенту перечислением схемы — отсюда, из `choices` полей модели.
@Freezed()
abstract class PatchedTeamProfile with _$PatchedTeamProfile {
  const factory PatchedTeamProfile({
    String? name,
    @JsonKey(name: 'emblem_symbol')
    EmblemSymbolEnum? emblemSymbol,
    @JsonKey(name: 'emblem_color')
    EmblemColorEnum? emblemColor,
  }) = _PatchedTeamProfile;
  
  factory PatchedTeamProfile.fromJson(Map<String, Object?> json) => _$PatchedTeamProfileFromJson(json);
}
