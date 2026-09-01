// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'player_short.dart';
import 'position_enum.dart';
import 'team_short.dart';

part 'player_price.freezed.dart';
part 'player_price.g.dart';

/// Строка прайс-листа серии (§6.3): кого можно купить, за сколько и на какую линию.
///
/// Позиция и клуб берутся из самой строки, а не из справочника игрока: серия замораживает.
/// оба (решение kickoff этапа 2), и именно по ним считаются схема состава и лимит «три из.
/// одного клуба». Покажи здесь `Player.position` — и клиент дублировал бы валидацию (§11).
/// по одним правилам, а сервер отклонял бы состав по другим.
///
/// Очков в строке нет намеренно (решение kickoff этапа 4): они хранятся построчно НА.
/// КОМАНДУ, и у игрока, которого не держит никто, начислений нет вовсе — пустое поле.
/// читалось бы как честный ноль.
@Freezed()
abstract class PlayerPrice with _$PlayerPrice {
  const factory PlayerPrice({
    required int id,
    required PlayerShort player,
    required TeamShort? club,
    required String price,
    required PositionEnum position,
  }) = _PlayerPrice;
  
  factory PlayerPrice.fromJson(Map<String, Object?> json) => _$PlayerPriceFromJson(json);
}
