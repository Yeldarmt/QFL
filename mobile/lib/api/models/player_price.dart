// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'availability.dart';
import 'player_season_stats.dart';
import 'player_short.dart';
import 'position_enum.dart';
import 'team_short.dart';

part 'player_price.freezed.dart';
part 'player_price.g.dart';

/// Строка прайс-листа серии (§6.3): кого можно купить, за сколько и чего он стоит на поле.
///
/// Позиция и клуб берутся из самой строки, а не из справочника игрока: серия замораживает.
/// оба (решение kickoff этапа 2), и именно по ним считаются схема состава и лимит «три из.
/// одного клуба». Покажи здесь `Player.position` — и клиент дублировал бы валидацию (§11).
/// по одним правилам, а сервер отклонял бы состав по другим.
///
/// **Пустое поле и ноль здесь значат разное.** `points`, `form`, `season_stats` и.
/// `availability` пусты, когда сказать нечего: игрок не выходил на поле, сезон ещё не.
/// сыгран, сведений о готовности не поступало. Ноль в очках означает «сыграл и ничего не.
/// заработал», а `availability: null` — «мы не знаем», а не «здоров»: отдаёт ли активный.
/// источник травмы вообще, видно по `injuries_supported` серии.
@Freezed()
abstract class PlayerPrice with _$PlayerPrice {
  const factory PlayerPrice({
    required int id,
    required PlayerShort player,
    required TeamShort? club,
    required String price,
    required PositionEnum position,
    @JsonKey(name: 'season_stats')
    required PlayerSeasonStats? seasonStats,

    /// Сумма очков за серию; null — на поле в серии не выходил.
    required int? points,

    /// Очки по последним турам серии, от раннего к позднему. Длина одинакова у всех игроков, иначе спарклайны не сравнить; null в позиции тура — не играл.
    required List<int?> form,

    /// Номера туров, к которым относятся числа `form`: индексы совпадают. Едут в строке, а не в серии, чтобы очки и их туры нельзя было склеить из разных снимков — клиент кеширует серию и прайс-лист порознь.
    @JsonKey(name: 'form_round_numbers')
    required List<int> formRoundNumbers,

    /// Среднее по сыгранным турам формы — число, по которому идёт сортировка `form`. Отдаётся готовым, чтобы клиентский порядок не разошёлся с серверным на округлении.
    @JsonKey(name: 'form_average')
    required double? formAverage,

    /// Доля команд серии, держащих игрока, в процентах; null — состав не собрал никто, и доля не определена.
    required double? ownership,
    required Availability? availability,
  }) = _PlayerPrice;
  
  factory PlayerPrice.fromJson(Map<String, Object?> json) => _$PlayerPriceFromJson(json);
}
