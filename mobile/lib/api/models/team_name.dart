// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'team_name.freezed.dart';
part 'team_name.g.dart';

/// Тело создания и переименования команды: только имя.
///
/// Серия телом не спрашивается: команда заводится в той, в которую играют сейчас.
/// (`series.current_series`). Позволь выбирать серию запросом — и клиент получил бы право.
/// завести команду в черновой или уже завершённой.
@Freezed()
abstract class TeamName with _$TeamName {
  const factory TeamName({
    required String name,
  }) = _TeamName;
  
  factory TeamName.fromJson(Map<String, Object?> json) => _$TeamNameFromJson(json);
}
