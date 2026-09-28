// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'account_level.dart';
import 'language_enum.dart';

part 'patched_me.freezed.dart';
part 'patched_me.g.dart';

/// Профиль: имя, любимый клуб, язык (§4.5) и уровень аккаунта (неделя 12).
///
/// Телефон и почта только на чтение: они — способ входа, а не поле анкеты, и менять их.
/// правкой профиля нельзя, иначе владение новым номером никем не проверяется.
@Freezed()
abstract class PatchedMe with _$PatchedMe {
  const factory PatchedMe({
    int? id,
    String? phone,
    String? email,
    @JsonKey(name: 'display_name')
    String? displayName,
    @JsonKey(name: 'favorite_team')
    int? favoriteTeam,
    LanguageEnum? language,
    AccountLevel? level,
  }) = _PatchedMe;
  
  factory PatchedMe.fromJson(Map<String, Object?> json) => _$PatchedMeFromJson(json);
}
