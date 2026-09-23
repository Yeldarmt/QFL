// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'team_ref.dart';

part 'round_summary.freezed.dart';
part 'round_summary.g.dart';

/// Сводка тура: среднее и максимум по серии рядом со своим итогом (§6.3).
///
/// Тур здесь — номером, а не вложенным объектом, в отличие от расшифровки и «Моей команды».
/// Вложенный тур везёт с собой дедлайн, статус и пары клубов всех восьми матчей, а сводку.
/// спрашивают ради трёх чисел на доме — и тур, о котором спросили, клиент к этому моменту.
/// уже знает: он назвал его номером в самом запросе.
///
/// Пустые `average` и `highest` означают «итогов за тур не записано ни у кого», а не ноль:.
/// ноль на доме читался бы как «все сыграли и не набрали».
@Freezed()
abstract class RoundSummary with _$RoundSummary {
  const factory RoundSummary({
    required int round,

    /// Среднее очков за тур, округлённое до целого.
    required int? average,
    required int? highest,
    @JsonKey(name: 'highest_team')
    required TeamRef? highestTeam,

    /// Итог спрашивающего за этот тур. Пусто, если команды в серии нет.
    @JsonKey(name: 'my_total')
    required int? myTotal,

    /// Сколько команд вошло в выборку — тех, у кого за тур есть итог.
    required int teams,
  }) = _RoundSummary;
  
  factory RoundSummary.fromJson(Map<String, Object?> json) => _$RoundSummaryFromJson(json);
}
