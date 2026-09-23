// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'round_fixture.freezed.dart';
part 'round_fixture.g.dart';

/// Пара клубов в туре серии: кто дома, кто в гостях.
///
/// Клубы — идентификаторами, а не вложенными объектами, и это решение о весе ответа.
/// (kickoff этапа 1 недели 10): справочник клубов клиент держит целиком и кеширует.
/// (`/api/v1/teams/`), а вложенный `TeamShortSerializer` весит в разы больше самой пары —.
/// в нём три языка, логотип и четыре цвета.
@Freezed()
abstract class RoundFixture with _$RoundFixture {
  const factory RoundFixture({
    required int id,
    required int home,
    required int away,
  }) = _RoundFixture;
  
  factory RoundFixture.fromJson(Map<String, Object?> json) => _$RoundFixtureFromJson(json);
}
