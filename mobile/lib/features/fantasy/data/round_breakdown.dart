/// Расшифровка очков за тур: за что начислено каждому и как сложился
/// итог (§4.3).
///
/// §4.3 называет расшифровку самой важной технической частью продукта: при
/// первом спорном случае она либо объясняет число, либо теряет доверие ко
/// всему продукту. Отсюда главное свойство этого файла — **сумма показанных
/// строк обязана сходиться с итогом тура до очка** (§10, метрика доверия: ноль
/// расхождений с ручным расчётом).
///
/// Правил игры здесь нет и быть не может. Кто попал в зачёт, кто вышел по
/// автозамене и чьи очки удвоились, решает сервер (`lineup.effective_squad`) и
/// присылает готовым раскладом `reckoning`; клиент только складывает. Повторить
/// эти правила на Dart означало бы второй источник истины, который разойдётся с
/// первым на ближайшей правке, — §11 запрещает это прямо (решение kickoff
/// этапа 6 недели 6).
///
/// Формула сложения повторена тестом бэкенда (`client_total` в
/// `tests/test_fantasy_points_api.py`) об один и тот же ответ: разойтись молча
/// две копии одной арифметики могут только так.
library;

import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';

/// Место игрока в автозамене тура (§4.1).
enum SubRole {
  /// Вышел со скамейки вместо не сыгравшего.
  cameOn,

  /// На поле не вышел, его место занял запасной.
  wentOff,
}

/// Строка расшифровки по одному игроку.
@immutable
class PlayerBreakdown {
  /// Создаёт строку игрока.
  const PlayerBreakdown({
    required this.row,
    required this.entries,
    required this.isCounted,
    required this.multiplier,
    this.subRole,
  });

  /// Место игрока в составе: старт или скамейка, очередь замены, повязка.
  final SquadPlayer row;

  /// Начисления игрока за тур, включая отменённые после VAR.
  final List<PointsEntry> entries;

  /// Очки игрока пошли в зачёт команды.
  ///
  /// У запасного это правда только со «Скамейкой в дело» или после выхода по
  /// автозамене. Не попавший в зачёт из расшифровки не убирается: очки он
  /// заработал, и молча спрятанная строка выглядела бы потерянными очками.
  final bool isCounted;

  /// Во сколько раз считаются очки игрока: ×2 у капитана, ×3 с тройным.
  ///
  /// Единица у всех остальных — и у назначенного капитана, который на поле не
  /// вышел: повязку в этом случае забрал вице-капитан, и множитель приходит от
  /// сервера уже с учётом подмены.
  final int multiplier;

  /// Роль в автозамене; `null` — игрок ни выходил, ни уходил.
  final SubRole? subRole;

  /// Игрок.
  PlayerShort get player => row.player;

  /// Очки удваиваются: этот игрок и есть капитан по факту.
  bool get isCaptain => multiplier > 1;

  /// Очки игрока за тур: неотменённые начисления, без множителя.
  ///
  /// Отменённое после VAR не складывается, но и не выбрасывается: строка
  /// остаётся объяснением упавшего числа (§4.3).
  int get points => entries
      .where((entry) => !(entry.isVoided ?? false))
      .fold(0, (sum, entry) => sum + entry.points);

  /// Сколько игрок принёс команде: ноль, если в зачёт не попал.
  int get counted => isCounted ? points : 0;

  /// Лишние очки за повязку — то, что множитель добавляет сверх зачёта.
  int get captainBonus => isCounted ? points * (multiplier - 1) : 0;
}

/// Расшифровка тура целиком.
@immutable
class RoundBreakdown {
  const RoundBreakdown._({
    required this.round,
    required this.starters,
    required this.bench,
    required this.captainBonus,
    required this.playerPoints,
    required this.isCounted,
  });

  /// Расшифровка ответа [round].
  factory RoundBreakdown.of(RoundPoints round) {
    final layout = SquadLayout.of(round.squad);
    final reckoning = round.reckoning;
    final counted = reckoning?.counted.toSet() ?? const <int>{};

    final byPlayer = <int, List<PointsEntry>>{};
    for (final entry in round.entries) {
      byPlayer.putIfAbsent(entry.player.id, () => []).add(entry);
    }

    final cameOn = {
      for (final sub in reckoning?.substitutions ?? const <Substitution>[])
        sub.playerIn,
    };
    final wentOff = {
      for (final sub in reckoning?.substitutions ?? const <Substitution>[])
        sub.playerOut,
    };

    PlayerBreakdown lineOf(SquadPlayer row) {
      final id = row.player.id;
      return PlayerBreakdown(
        row: row,
        entries: byPlayer[id] ?? const [],
        isCounted: counted.contains(id),
        multiplier: id == reckoning?.captain ? reckoning!.captainMultiplier : 1,
        subRole: cameOn.contains(id)
            ? SubRole.cameOn
            : wentOff.contains(id)
            ? SubRole.wentOff
            : null,
      );
    }

    final starters = [
      for (final (position, rows) in layout.starters)
        (position, rows.map(lineOf).toList()),
    ];
    final bench = layout.bench.map(lineOf).toList();
    final lines = [
      for (final (_, rows) in starters) ...rows,
      ...bench,
    ];

    return RoundBreakdown._(
      round: round,
      starters: starters,
      bench: bench,
      playerPoints: lines.fold(0, (sum, line) => sum + line.counted),
      captainBonus: lines.fold(0, (sum, line) => sum + line.captainBonus),
      // Расклада нет — тур не считали ни разу. Это не «набрал ноль»: показывать
      // расшифровку, все строки которой не в зачёте, значило бы соврать, что
      // очки уже подведены.
      isCounted: reckoning != null,
    );
  }

  /// Ответ сервера, из которого собрана расшифровка.
  final RoundPoints round;

  /// Стартовый состав по амплуа от ворот к атаке.
  final List<(PositionEnum, List<PlayerBreakdown>)> starters;

  /// Скамейка в порядке выхода на замену.
  final List<PlayerBreakdown> bench;

  /// Очки, принесённые игроками зачёта, без повязки.
  final int playerPoints;

  /// Лишние очки за повязку — отдельной строкой, а не спрятанные в сумме.
  ///
  /// Критерий приёмки этапа: удвоение видно как самостоятельное слагаемое.
  /// Иначе капитан выглядел бы игроком, который просто набрал вдвое больше.
  final int captainBonus;

  /// Очки тура уже подводили — расклад зачёта пришёл.
  final bool isCounted;

  /// Штраф за трансферы сверх бесплатных (§4.1); ноль — штрафа не было.
  int get transferCost => round.transferCost ?? 0;

  /// Ручная корректировка администратора (§4.3); ноль — очки никто не правил.
  int get adjustment => round.adjustment?.points ?? 0;

  /// Итог, сложенный из показанных строк.
  ///
  /// Существует ради одного: сойтись с `round.total`, который считает сервер.
  /// Пользователю показывается серверный итог — он источник истины и попадает в
  /// таблицы лиг, — а это число держит его проверяемым.
  int get total => playerPoints + captainBonus - transferCost + adjustment;

  /// Капитан по факту — тот, чьи очки удвоились; `null` — повязки в туре нет.
  ///
  /// В расшифровке, а не в каждом виджете, который его показывает: экран очков
  /// берёт отсюда множитель для подписи строки бонуса, карточка шеринга —
  /// фамилию, и две копии поиска разошлись бы на первом же правиле про
  /// подменившего капитана вице-капитана.
  PlayerBreakdown? get captain {
    for (final line in lines) {
      if (line.isCaptain) return line;
    }
    return null;
  }

  /// Все строки расшифровки в порядке поля: старт, затем скамейка.
  List<PlayerBreakdown> get lines => [
    for (final (_, rows) in starters) ...rows,
    ...bench,
  ];
}
