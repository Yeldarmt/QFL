// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'club_side.freezed.dart';
part 'club_side.g.dart';

/// Сторона встречи клубов: клуб, его средний балл за тур и сколько человек его дали.
///
/// Клуб — идентификатором, а не вложенным объектом, по тому же решению, что и в паре тура.
/// (`RoundFixtureSerializer`, kickoff этапа 1 недели 10): справочник клубов клиент держит.
/// целиком и кеширует, а вложенный `TeamShortSerializer` везёт три языка, логотип и четыре.
/// цвета — в таблице за серию это шестнадцать лишних копий одного и того же.
@Freezed()
abstract class ClubSide with _$ClubSide {
  const factory ClubSide({
    required int club,

    /// Средний балл болельщиков клуба за тур, округлённый до целого. Пусто — за клуб в туре не играл никто.
    required int? average,

    /// Сколько болельщиков клуба сыграли в туре.
    required int fans,
  }) = _ClubSide;
  
  factory ClubSide.fromJson(Map<String, Object?> json) => _$ClubSideFromJson(json);
}
