import 'package:intl/intl.dart';

/// Часовой пояс лиги и форматирование времени в нём.
///
/// Время матча показывается по календарю лиги, а не по часам устройства
/// (§2.1, решение kickoff этапа 4): афиша, комментатор и приложение должны
/// называть один и тот же час, иначе двое болельщиков в одном чате видят
/// разное время одного матча.
///
/// Dart знает только местное время и UTC — базы часовых поясов в SDK нет, а
/// тянуть её целиком ради одной зоны противоречит CLAUDE.md. Поэтому
/// смещение резолвится по имени зоны из `/config/.timezone`: Казахстан с
/// 1 марта 2024 года целиком живёт в UTC+5 и часы не переводит, так что
/// фиксированного смещения достаточно (проверено по базе часовых поясов
/// системы для зимней и летней дат). Незнакомое имя — не повод показать
/// неверный час: тогда берётся часовой пояс устройства.
class LeagueTime {
  /// Время в зоне с постоянным смещением [offset].
  const LeagueTime.withOffset(Duration offset) : _offset = offset;

  /// Время в часовом поясе устройства — фолбэк для незнакомой зоны.
  const LeagueTime.deviceZone() : _offset = null;

  /// Время лиги по имени зоны из `/config/`.
  factory LeagueTime.forZone(String? zoneName) {
    final offset = zoneName == null ? null : _fixedOffsets[zoneName];
    return offset == null
        ? const LeagueTime.deviceZone()
        : LeagueTime.withOffset(offset);
  }

  /// Часовые пояса, смещение которых постоянно и потому известно без базы.
  ///
  /// Все зоны Казахстана после реформы 2024 года — UTC+5 без перевода часов.
  static const _fixedOffsets = <String, Duration>{
    'Asia/Almaty': Duration(hours: 5),
    'Asia/Aqtau': Duration(hours: 5),
    'Asia/Aqtobe': Duration(hours: 5),
    'Asia/Atyrau': Duration(hours: 5),
    'Asia/Oral': Duration(hours: 5),
    'Asia/Qostanay': Duration(hours: 5),
    'Asia/Qyzylorda': Duration(hours: 5),
    'UTC': Duration.zero,
  };

  final Duration? _offset;

  /// Переводит момент времени в часы лиги.
  DateTime toLeagueZone(DateTime instant) {
    final offset = _offset;
    return offset == null ? instant.toLocal() : instant.toUtc().add(offset);
  }

  /// Часы и минуты: «14:00».
  String formatTime(DateTime instant, String locale) =>
      DateFormat.Hm(locale).format(toLeagueZone(instant));

  /// День и время: «7 наурыз, 14:00».
  ///
  /// Порядок частей задаёт локаль, а не склейка строк в коде: у казахской и
  /// английской записи он разный.
  String formatDayAndTime(DateTime instant, String locale) =>
      DateFormat.MMMd(locale).add_Hm().format(toLeagueZone(instant));

  /// Только день и месяц: «7 наурыз». Заголовок колонки тура сетки FDR не
  /// несёт часа матча — там его несколько, и общее время сбило бы с толку.
  String formatDate(DateTime instant, String locale) =>
      DateFormat.MMMd(locale).format(toLeagueZone(instant));
}
