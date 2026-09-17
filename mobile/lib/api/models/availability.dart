// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:freezed_annotation/freezed_annotation.dart';

import 'availability_origin_enum.dart';
import 'availability_status_enum.dart';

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
///
/// `status` и `origin` — перечисления контракта, а не строки: подпись каждому коду клиент.
/// берёт из ARB исчерпывающим `switch` по сгенерированному типу, и незнакомое значение.
/// обязано ломать сборку приложения, а не показываться пользователю прочерком. `source_status`.
/// остаётся строкой намеренно: он едет для разбора, витрина по нему не ветвится, а пустое.
/// значение («источник молчал») в набор не входит и завело бы в схеме третий набор из тех же.
/// статусов плюс пустая строка.
///
/// Заметки (`manual_note` / `source_note`) в контракт НЕ идут. Это свободный текст.
/// администратора о здоровье названного человека, а прайс-лист открыт `AllowAny` — поле.
/// отдавало бы такие сведения любому анонимному клиенту. Витрина заметку и так не.
/// показывает (решение kickoff этапа 6 недели 8: текст одноязычен и в казахском интерфейсе.
/// приехал бы на языке ввода), так что публичным его делала только забытая строка.
/// сериализатора. Понадобится разбор с заметкой — ему нужен свой эндпоинт под правами.
/// администратора, а не поле в открытом прайс-листе.
@Freezed()
abstract class Availability with _$Availability {
  const factory Availability({
    required AvailabilityStatusEnum status,
    required AvailabilityOriginEnum origin,
    @JsonKey(name: 'source_status')
    required String sourceStatus,
  }) = _Availability;
  
  factory Availability.fromJson(Map<String, Object?> json) => _$AvailabilityFromJson(json);
}
