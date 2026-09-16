// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

part 'availability.freezed.dart';
part 'availability.g.dart';

/// Готовность игрока к ближайшему туру — и на чём она стоит.
///
/// `origin` едет рядом со статусом, потому что «источник сообщил о травме», «система вывела.
/// дисквалификацию из протокола» и «администратор отметил вручную» — утверждения разной.
/// надёжности, и §4.3 требует показывать, на чём стоит то, что система говорит об игроке.
///
/// `source_status` — значение источника, перекрытое ручной отметкой: оно хранится рядом с.
/// ручным, а не вместо него (решение kickoff этапа 4 недели 8), иначе разбор не мог бы.
/// показать, что именно администратор перекрыл.
@Freezed()
abstract class Availability with _$Availability {
  const factory Availability({
    required String status,
    required String origin,
    required String note,
    @JsonKey(name: 'source_status')
    required String sourceStatus,
  }) = _Availability;
  
  factory Availability.fromJson(Map<String, Object?> json) => _$AvailabilityFromJson(json);
}
