import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/positions.dart';

/// Сколько игроков в составе, в старте и на скамейке (§4.1).
///
/// Числа живут здесь, а не в вёрстке: пустое поле рисуется по ним же, что и
/// заполненное, и разойдись они — экран нового пользователя обещал бы состав
/// другого размера, чем примет бэкенд (`SquadWriteSerializer`).
const int squadSize = 15;

/// Игроков в стартовом составе.
const int startersSize = 11;

/// Игроков на скамейке.
const int benchSize = squadSize - startersSize;

/// Состав §4.1: сколько игроков какого амплуа в него входит.
///
/// Здесь, а не в виджете поля, по той же причине, что и размеры выше: это
/// правило серии, по которому рисуется пустое поле, и разъедься оно с
/// `squadSize`, экран показал бы состав, которого бэкенд не примет.
///
/// Порядок — футбольный, как у `positionOrder`: пустое поле и заполненное
/// обязаны читаться сверху вниз одинаково.
const squadScheme = <(PositionEnum, int)>[
  (PositionEnum.gk, 2),
  (PositionEnum.def, 5),
  (PositionEnum.mid, 5),
  (PositionEnum.fwd, 3),
];

/// Раскладка состава на поле: старт по амплуа и скамейка в порядке автозамен.
///
/// Чистая структура, а не виджет: порядок скамейки решает, кто выйдет вместо
/// не сыгравшего (§4.1), и проверять его кадрами экрана значило бы проверять
/// вёрстку вместо правила.
@immutable
class SquadLayout {
  /// Создаёт раскладку.
  const SquadLayout({
    required this.starters,
    required this.bench,
    required this.isInherited,
    this.captainId,
    this.viceCaptainId,
  });

  /// Раскладка состава [squad]; `null` — команда есть, но состав не выставлен.
  ///
  /// Пустой состав и отсутствующий — одно и то же состояние экрана: и там и
  /// там показывать нечего, а различать их значило бы завести две ветки под
  /// одну картинку.
  factory SquadLayout.of(Squad? squad) {
    final rows = squad?.rows ?? const <SquadPlayer>[];

    return SquadLayout(
      starters: groupByPosition(
        rows.where((row) => row.isStarter),
        (row) => row.player.position,
      ),
      bench: benchInOrder(rows),
      isInherited: squad?.isInherited ?? false,
      captainId: playerIdWhere(rows, (row) => row.isCaptain ?? false),
      viceCaptainId: playerIdWhere(rows, (row) => row.isViceCaptain ?? false),
    );
  }

  /// Стартовый состав, сгруппированный по амплуа от ворот к атаке.
  final List<(PositionEnum, List<SquadPlayer>)> starters;

  /// Скамейка в порядке выхода на замену.
  final List<SquadPlayer> bench;

  /// Состав перешёл из прошлого тура и будет унаследован, если его не править.
  final bool isInherited;

  /// Капитан, чьи очки удваиваются (§4.1); `null` — не назначен.
  ///
  /// Идентификатором, а не флагом на строке игрока: в режиме правки повязка
  /// живёт в несохранённом составе и с флагом из ответа сервера расходится, а
  /// поле обязано рисовать одну и ту же повязку в обоих режимах.
  final int? captainId;

  /// Вице-капитан; `null` — не назначен.
  final int? viceCaptainId;

  /// Сколько игроков уже выставлено.
  int get filled =>
      starters.fold(0, (total, group) => total + group.$2.length) +
      bench.length;

  /// Состав ещё не собран.
  bool get isEmpty => filled == 0;
}

/// Запасные из [rows] в порядке выхода на замену.
///
/// Общая для раскладки и для правки состава (`SquadDraft`): порядок скамейки
/// решает, кто выйдет вместо не сыгравшего (`lineup.py:182`), и две копии
/// этого правила однажды показали бы очередь, отличную от той, по которой
/// считает бэкенд.
///
/// Строки без номера очереди встают в конец. В базе таких быть не может —
/// `CheckConstraint fantasysquad_bench_order_for_bench_only` требует его у
/// каждого запасного, — но в контракте поле необязательное, и запас здесь
/// защищает от расхождения контракта с базой, а не от известного случая.
List<SquadPlayer> benchInOrder(Iterable<SquadPlayer> rows) =>
    rows.where((row) => !row.isStarter).toList()
      ..sort(
        (a, b) =>
            (a.benchOrder ?? benchSize).compareTo(b.benchOrder ?? benchSize),
      );

/// Идентификатор первого игрока, для которого [test] истинно; `null` — нет.
int? playerIdWhere(
  Iterable<SquadPlayer> rows,
  bool Function(SquadPlayer) test,
) {
  for (final row in rows) {
    if (test(row)) return row.player.id;
  }
  return null;
}
