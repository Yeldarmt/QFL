// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'account_level.freezed.dart';
part 'account_level.g.dart';

/// Уровень аккаунта и то, чем он подписан в профиле (XP, неделя 12).
///
/// Подпись отдаётся тремя языками, как везде: смена языка в офлайне иначе показала бы.
/// старое слово (§3.4). `name` — та же подпись на языке запроса, чтобы клиенту не пришлось.
/// повторять выбор поля.
///
/// `next_points_from` пуст на верхней ступени шкалы — законный конец лестницы, а не ошибка:.
/// строка профиля показывает уровень без «осталось N».
///
/// Сумма очков едет внутри уровня, а не отдельным полем профиля: она и уровень выводятся из.
/// одного запроса и врозь не встречаются, а двумя независимыми полями дали бы клиенту четыре.
/// состояния, из которых два невозможны.
@Freezed()
abstract class AccountLevel with _$AccountLevel {
  const factory AccountLevel({
    required int level,
    required String name,
    @JsonKey(name: 'name_kk')
    required String nameKk,
    @JsonKey(name: 'name_ru')
    required String nameRu,
    @JsonKey(name: 'name_en')
    required String nameEn,
    @JsonKey(name: 'points_from')
    required int pointsFrom,
    @JsonKey(name: 'next_points_from')
    required int? nextPointsFrom,
    @JsonKey(name: 'total_points')
    required int totalPoints,
  }) = _AccountLevel;
  
  factory AccountLevel.fromJson(Map<String, Object?> json) => _$AccountLevelFromJson(json);
}
