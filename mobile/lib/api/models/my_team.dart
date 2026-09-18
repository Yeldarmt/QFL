// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'chip_enum.dart';
import 'emblem_color_enum.dart';
import 'emblem_symbol_enum.dart';
import 'fantasy_round_short.dart';
import 'squad.dart';

part 'my_team.freezed.dart';
part 'my_team.g.dart';

/// Моя команда: всё, из чего собирается экран «Моя команда» (§8), одним ответом.
///
/// Бюджет, остаток бесплатных трансферов и обратный отсчёт §8 требует держать на виду.
/// всегда — то есть каждый из них иначе стал бы отдельным запросом на слабой сети (§3.2).
///
/// Тур здесь — открытый тур серии, тот же, что отдаёт витрина: правится всегда он.
/// Завершённые туры смотрят расшифровкой очков, которая спрашивает свой тур явным номером.
@Freezed()
abstract class MyTeam with _$MyTeam {
  const factory MyTeam({
    required int id,
    required String name,
    required int series,
    @JsonKey(name: 'budget_left')
    required String budgetLeft,

    /// Фишка серии → тур, в котором она сыграна.
    @JsonKey(name: 'chips_used')
    required Map<String, int> chipsUsed,
    required FantasyRoundShort? round,
    required Squad? squad,

    /// Бесплатных трансферов на входе в открытый тур; null — открытых туров нет.
    @JsonKey(name: 'free_transfers')
    required int? freeTransfers,

    /// Набор игроков, против которого считается дифф трансферов открытого тура. Пустой список — сравнивать не с чем, состав собирается впервые; null — открытых туров нет. Разбор — в докстроке `teams.MyTeam`.
    @JsonKey(name: 'transfer_baseline')
    required List<int>? transferBaseline,

    /// Фишка открытого тура.
    ///
    /// * `triple_captain` - Тройной капитан.
    /// * `bench_boost` - Скамейка в дело.
    /// * `wildcard` - Wildcard.
    required ChipEnum? chip,

    /// Символ эмблемы команды.
    ///
    /// * `shield` - Щит.
    /// * `ball` - Мяч.
    /// * `star` - Звезда.
    /// * `flame` - Пламя.
    /// * `bolt` - Молния.
    /// * `mountain` - Гора.
    /// * `leopard` - Барс.
    /// * `anchor` - Якорь.
    /// * `sun` - Солнце.
    /// * `diamond` - Алмаз.
    @JsonKey(name: 'emblem_symbol')
    required EmblemSymbolEnum emblemSymbol,

    /// Цвет эмблемы команды — слот палитры приложения, а не значение цвета.
    ///
    /// * `gold` - Золотой.
    /// * `crimson` - Багряный.
    /// * `azure` - Синий.
    /// * `emerald` - Изумрудный.
    /// * `violet` - Фиолетовый.
    /// * `teal` - Бирюзовый.
    /// * `orange` - Оранжевый.
    /// * `steel` - Стальной.
    @JsonKey(name: 'emblem_color')
    required EmblemColorEnum emblemColor,
  }) = _MyTeam;
  
  factory MyTeam.fromJson(Map<String, Object?> json) => _$MyTeamFromJson(json);
}
