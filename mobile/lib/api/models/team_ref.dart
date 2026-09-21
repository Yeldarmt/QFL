// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'emblem_color_enum.dart';
import 'emblem_symbol_enum.dart';

part 'team_ref.freezed.dart';
part 'team_ref.g.dart';

/// Ссылка на команду: идентификатор, имя и эмблема. Тур смотрят и у соперника по лиге.
///
/// Эмблема едет вместе с именем, потому что вместе с именем она и показывается: холст.
/// шеринга подписывает картинку командой, и у карточки состава эмблема была бы, а у.
/// карточки итога тура — нет, хотя рамка у них общая ровно ради узнаваемости.
/// (`share_card.dart`). Таблица лиги эти поля пока не рисует.
@Freezed()
abstract class TeamRef with _$TeamRef {
  const factory TeamRef({
    required int id,
    required String name,
    @JsonKey(name: 'emblem_symbol')
    required EmblemSymbolEnum emblemSymbol,
    @JsonKey(name: 'emblem_color')
    required EmblemColorEnum emblemColor,
  }) = _TeamRef;
  
  factory TeamRef.fromJson(Map<String, Object?> json) => _$TeamRefFromJson(json);
}
