import 'package:qfl/api/export.dart';

/// Порядок амплуа — футбольный, от ворот к атаке (§2.3).
///
/// Бэкенд сортирует игроков по коду амплуа, то есть по алфавиту: DEF, FWD, GK,
/// MID. Читать состав в таком порядке невозможно, поэтому порядок задаёт
/// клиент; менять сортировку на бэкенде значило бы зашить в контракт
/// представление одного экрана.
const List<PositionEnum> positionOrder = [
  PositionEnum.gk,
  PositionEnum.def,
  PositionEnum.mid,
  PositionEnum.fwd,
];

/// Группирует игроков по амплуа в порядке [positionOrder].
///
/// Один код на состав клуба (§2.3) и на составы матча (§2.1): группировка там
/// и там означает одно и то же, а две копии успели бы разойтись — на экране
/// матча вратарь оказался бы в другом месте, чем на экране клуба.
///
/// Пустые амплуа группы не получают. Незнакомое клиенту амплуа не теряется:
/// генератор сводит его к `$unknown`, и такая группа встаёт в конец — молча
/// спрятать игрока хуже, чем показать его под общей подписью.
List<(PositionEnum, List<T>)> groupByPosition<T>(
  Iterable<T> items,
  PositionEnum Function(T) positionOf,
) {
  final byPosition = <PositionEnum, List<T>>{};
  for (final item in items) {
    byPosition.putIfAbsent(positionOf(item), () => []).add(item);
  }

  final known = positionOrder
      .where(byPosition.containsKey)
      .map((position) => (position, byPosition.remove(position)!));
  final rest = byPosition.entries.map((entry) => (entry.key, entry.value));
  return [...known, ...rest];
}

/// Амплуа как значение фильтра прайс-листа.
extension PositionAsFilter on PositionEnum {
  /// То же амплуа в виде параметра запроса; `null` — код клиенту незнаком.
  ///
  /// Генератор развёл один справочник на два перечисления: `PositionEnum` —
  /// поле ответа, `Position` — значение параметра `position`. Строки у них
  /// общие («GK», «DEF», «MID», «FWD»), и перевод идёт по ним, а не таблицей:
  /// таблица разошлась бы с контрактом молча, а разбор чужой строки упадёт
  /// заметно.
  ///
  /// Незнакомое амплуа (`$unknown`) фильтром не становится: спросить бэкенд о
  /// коде, которого клиент не знает, нечем — а список без фильтра честнее
  /// пустого.
  Position? get asFilter {
    final code = json;
    return code == null ? null : Position.fromJson(code);
  }
}
