// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'club_battle_row.freezed.dart';
part 'club_battle_row.g.dart';

/// Строка таблицы битвы за серию: место, сыграно, В/Н/П, очки.
///
/// Очки — 3-1-0, как в настоящей таблице КПЛ, и подписи к столбцам клиент берёт из ARB:.
/// сервер отдаёт числа, а не заголовки (§3.1 — интерфейс переводится, данные нет).
@Freezed()
abstract class ClubBattleRow with _$ClubBattleRow {
  const factory ClubBattleRow({
    required int club,
    required int place,

    /// Состоявшихся встреч; несостоявшиеся по порогу не в счёт.
    required int played,
    required int won,
    required int drawn,
    required int lost,
    required int points,

    /// Сумма средних баллов клуба по состоявшимся встречам — разряд после очков.
    @JsonKey(name: 'average_total')
    required int averageTotal,
  }) = _ClubBattleRow;
  
  factory ClubBattleRow.fromJson(Map<String, Object?> json) => _$ClubBattleRowFromJson(json);
}
