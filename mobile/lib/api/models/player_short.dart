// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'position_enum.dart';

part 'player_short.freezed.dart';
part 'player_short.g.dart';

/// Игрок в составе и таймлайне матча.
///
/// Экран матча (§2.1) подписывает события и заявки именами, а события ссылаются на игрока.
/// идентификатором. Без этого сериализатора клиенту пришлось бы дозапрашивать каждого.
/// игрока поимённо — на матч это порядка сорока запросов, и ни один из них не работает.
/// в офлайне (§3.4). Три языка здесь по той же причине, что и у клуба: смена языка без.
/// сети обязана перерисовать уже показанный матч.
@Freezed()
abstract class PlayerShort with _$PlayerShort {
  const factory PlayerShort({
    required int id,

    /// У игрока нет поля `name_ru` — русская форма и есть `full_name` из источника.
    required String name,
    @JsonKey(name: 'first_name')
    required String firstName,
    @JsonKey(name: 'last_name')
    required String lastName,
    required PositionEnum position,
    @JsonKey(name: 'photo_url_avatar')
    required String photoUrlAvatar,
    @JsonKey(name: 'name_kk')
    String? nameKk,
    @JsonKey(name: 'name_en')
    String? nameEn,
  }) = _PlayerShort;
  
  factory PlayerShort.fromJson(Map<String, Object?> json) => _$PlayerShortFromJson(json);
}
