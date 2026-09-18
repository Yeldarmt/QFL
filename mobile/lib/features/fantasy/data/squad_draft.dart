import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/positions.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';

/// Стартовая одиннадцатка (§4.1): ровно один вратарь, не меньше трёх
/// защитников и хотя бы один нападающий.
///
/// Числа повторяют `backend/apps/fantasy/lineup.py:37-40` — и это осознанный
/// дубль правила, разрешённый §11 ровно как подсказка: перестановку, ломающую
/// схему, экран не принимает сам, чтобы человек узнал об этом в момент жеста,
/// а не после сохранения. Источник истины при этом остаётся на бэкенде:
/// разойдись числа — сервер откажет кодом `formation_invalid`, и подпись
/// этапа 1 покажет отказ.
const int goalkeepersOnPitch = 1;

/// Минимум защитников в старте.
const int minDefenders = 3;

/// Минимум нападающих в старте.
const int minForwards = 1;

/// Почему состав нельзя сохранить или почему перестановка не принимается.
///
/// Не коды сервера: до отправки сервер ничего не сказал, а показать причину
/// нужно в момент жеста. Подписи — в
/// `features/fantasy/data/squad_problem_label.dart`, и там же объяснено, почему
/// они рядом с фичей, а не в `core/l10n/` вместе с подписями кодов сервера.
enum SquadProblem {
  /// В старте не один вратарь.
  goalkeeper,

  /// В старте меньше трёх защитников.
  defenders,

  /// В старте нет нападающего.
  forwards,

  /// Капитан не назначен.
  captain,

  /// Вице-капитан не назначен.
  viceCaptain,
}

/// Состав, который пользователь правит, но ещё не отправил.
///
/// Отдельная модель, а не правка `Squad` из контракта: экран держит
/// несохранённое состояние, и сгенерированная модель ответа для этого не
/// годится — у неё нет ни понятия «изменено», ни правил перестановки.
///
/// Правила живут здесь, а не в виджете (§11): «перестановка есть обмен»,
/// «капитан выбирается из старта», «капитан, ушедший на скамейку, отдаёт
/// повязку вице» — это правила игры, и проверяются они таблицей значений, а
/// не кадрами экрана.
@immutable
class SquadDraft {
  const SquadDraft._({
    required this.starters,
    required this.bench,
    required this.captainId,
    required this.viceCaptainId,
    required this.isInherited,
    required this._origin,
  });

  /// Состав, только что собранный вручную из прайс-листа (`SquadAssembly`).
  ///
  /// Изменённым он рождается намеренно: сервер о нём ещё не знает вовсе, и
  /// сравнивать его не с чем — на сервере состава нет. Отсюда пустое «как
  /// пришло», из-за которого [isDirty] истинно с первого кадра, а кнопка
  /// сохранения в шапке появляется сразу.
  ///
  /// Повязок у него нет: их назначает человек, и до тех пор [problem] не
  /// пускает состав на сервер.
  factory SquadDraft.assembled(List<SquadPlayer> rows) => SquadDraft._(
    starters: rows.where((row) => row.isStarter).toList(),
    bench: benchInOrder(rows),
    captainId: null,
    viceCaptainId: null,
    isInherited: false,
    origin: const _Origin(
      starters: {},
      bench: [],
      captainId: null,
      viceCaptainId: null,
    ),
  );

  /// Правка состава [squad]; `null` — править нечего.
  ///
  /// Пустой и **недособранный** состав правке не подлежит вовсе, и это не
  /// упрощение: `SquadWrite` требует ровно одиннадцать и ровно четверых, то
  /// есть неполный состав сервер не примет ни в каком виде. Собирают его
  /// экраном выбора игроков (этап 5), а до тех пор поле показывает, из чего
  /// состав состоит, и не обещает перестановок, которых не сохранить.
  static SquadDraft? of(Squad? squad) {
    final rows = squad?.rows ?? const <SquadPlayer>[];
    final starters = rows.where((row) => row.isStarter).toList();
    final bench = benchInOrder(rows);
    if (starters.length != startersSize || bench.length != benchSize) {
      return null;
    }

    final captain = playerIdWhere(starters, (row) => row.isCaptain);
    final vice = playerIdWhere(starters, (row) => row.isViceCaptain);
    return SquadDraft._(
      starters: starters,
      bench: bench,
      captainId: captain,
      viceCaptainId: vice,
      isInherited: squad?.isInherited ?? false,
      origin: _Origin(
        starters: starters.map(_idOf).toSet(),
        bench: bench.map(_idOf).toList(),
        captainId: captain,
        viceCaptainId: vice,
      ),
    );
  }

  /// Стартовая одиннадцатка. Порядок внутри не значит ничего: очередь есть
  /// только у скамейки, и на проводе старт — множество.
  final List<SquadPlayer> starters;

  /// Скамейка в порядке выхода на замену.
  final List<SquadPlayer> bench;

  /// Капитан; `null` — не назначен, сохранить состав нельзя.
  final int? captainId;

  /// Вице-капитан; `null` — не назначен, сохранить состав нельзя.
  final int? viceCaptainId;

  /// Состав пришёл из прошлого тура и ещё ни разу не правился.
  final bool isInherited;

  /// Каким состав пришёл с сервера — то, с чем сравнивается «изменено».
  final _Origin _origin;

  /// Пользователь что-то поменял и это ещё не сохранено.
  bool get isDirty =>
      captainId != _origin.captainId ||
      viceCaptainId != _origin.viceCaptainId ||
      !setEquals(starters.map(_idOf).toSet(), _origin.starters) ||
      !listEquals(bench.map(_idOf).toList(), _origin.bench);

  /// Почему состав нельзя отправить; `null` — можно.
  SquadProblem? get problem {
    final formation = _formationProblem(starters);
    if (formation != null) return formation;
    if (captainId == null) return SquadProblem.captain;
    if (viceCaptainId == null) return SquadProblem.viceCaptain;
    return null;
  }

  /// Раскладка для поля.
  ///
  /// Плашка наследования гаснет с первой правкой: «если не менять, останется
  /// так» рядом с изменённым составом было бы неправдой.
  SquadLayout get layout => SquadLayout(
    starters: groupByPosition(starters, (row) => row.player.position),
    bench: bench,
    isInherited: isInherited && !isDirty,
    captainId: captainId,
    viceCaptainId: viceCaptainId,
  );

  /// Весь состав — пятнадцать идентификаторов.
  Set<int> get playerIds => {
    for (final row in [...starters, ...bench]) _idOf(row),
  };

  /// Игрок [playerId] сейчас в старте.
  bool isStarter(int playerId) => starters.any((row) => _idOf(row) == playerId);

  /// Амплуа игрока [playerId] в составе; `null` — его в составе нет.
  PositionEnum? positionOf(int playerId) {
    for (final row in [...starters, ...bench]) {
      if (_idOf(row) == playerId) return row.player.position;
    }
    return null;
  }

  /// Меняет игрока [outgoing] на [incoming] из прайс-листа — трансфер (§4.1).
  ///
  /// Пришедший занимает место ушедшего: был тот в старте — новый выходит в
  /// старте, был на скамейке — встаёт на его место в очереди автозамен.
  /// Иначе каждый трансфер сбрасывал бы расстановку, которую человек выстроил
  /// руками.
  ///
  /// Законность прихода (деньги, лимит клуба, амплуа) здесь не проверяется:
  /// она считается по прайс-листу, которого чистая модель состава не знает, —
  /// `refuseToPick` в `price_catalog.dart`. Повязку ушедшего подхватывает
  /// [_with] тем же правилом, что и при перестановке.
  SquadDraft replace(int outgoing, PlayerPrice incoming) {
    final row = SquadPlayer(
      player: incoming.player,
      club: incoming.club,
      isStarter: isStarter(outgoing),
      benchOrder: null,
      isCaptain: false,
      isViceCaptain: false,
    );
    return _with(
      starters: [
        for (final line in starters)
          if (_idOf(line) == outgoing) row else line,
      ],
      bench: [
        for (final line in bench)
          if (_idOf(line) == outgoing) row else line,
      ],
      captainId: captainId,
      viceCaptainId: viceCaptainId,
    );
  }

  /// Игроков [a] и [b] вообще можно менять местами.
  ///
  /// Двое из старта — не перестановка: старт не имеет мест, он множество, и
  /// обмен внутри него не изменил бы ничего. Экран поэтому на такой жест
  /// просто переносит выделение, а не показывает отказ.
  bool canSwap(int a, int b) => a != b && !(isStarter(a) && isStarter(b));

  /// Меняет [a] и [b] местами.
  ///
  /// Перестановка — всегда **обмен**: старт ровно одиннадцать, скамейка ровно
  /// четверо, и свободного места, куда можно перенести игрока, в составе нет.
  /// Обмен внутри скамейки — это смена очереди автозамены.
  ///
  /// Возвращает состав и причину отказа: перестановка, ломающая схему §4.1,
  /// не принимается, и человек узнаёт об этом в момент жеста, а не после
  /// сохранения. Промежуточных недопустимых состояний при этом не теряется —
  /// любую схему из состава 2-5-5-3 набирают обменами, каждый из которых
  /// оставляет старт законным.
  ({SquadDraft draft, SquadProblem? refusal}) swap(int a, int b) {
    if (!canSwap(a, b)) return (draft: this, refusal: null);

    final benchIds = bench.map(_idOf).toList();
    if (benchIds.contains(a) && benchIds.contains(b)) {
      final reordered = [...bench];
      final from = benchIds.indexOf(a);
      final to = benchIds.indexOf(b);
      reordered
        ..[from] = bench[to]
        ..[to] = bench[from];
      return (
        draft: _with(
          starters: starters,
          bench: reordered,
          captainId: captainId,
          viceCaptainId: viceCaptainId,
        ),
        refusal: null,
      );
    }

    final (starter, substitute) = isStarter(a) ? (a, b) : (b, a);
    final incoming = bench.firstWhere((row) => _idOf(row) == substitute);
    final outgoing = starters.firstWhere((row) => _idOf(row) == starter);
    final nextStarters = [
      for (final row in starters)
        if (_idOf(row) == starter) incoming else row,
    ];

    final refusal = _formationProblem(nextStarters);
    if (refusal != null) return (draft: this, refusal: refusal);

    return (
      draft: _with(
        starters: nextStarters,
        // Ушедший в старт освобождает своё место в очереди автозамен, а не
        // отправляет вышедшего в конец: очередь пользователь выстраивал сам.
        bench: [
          for (final row in bench)
            if (_idOf(row) == substitute) outgoing else row,
        ],
        captainId: captainId,
        viceCaptainId: viceCaptainId,
      ),
      refusal: null,
    );
  }

  /// Назначает [playerId] капитаном.
  ///
  /// Если он был вице-капитаном, повязки меняются местами: человек, делающий
  /// вице капитаном, хочет поменять их порядок, а не остаться без второго.
  SquadDraft withCaptain(int playerId) => _with(
    starters: starters,
    bench: bench,
    captainId: playerId,
    viceCaptainId: playerId == viceCaptainId ? captainId : viceCaptainId,
  );

  /// Назначает [playerId] вице-капитаном. Повязки так же меняются местами.
  SquadDraft withViceCaptain(int playerId) => _with(
    starters: starters,
    bench: bench,
    captainId: playerId == captainId ? viceCaptainId : captainId,
    viceCaptainId: playerId,
  );

  /// Тело запроса `PUT /my-team/squad/`. Зовётся, когда [problem] пуст.
  SquadWrite toWrite() => SquadWrite(
    starters: starters.map(_idOf).toList(),
    bench: bench.map(_idOf).toList(),
    captain: captainId!,
    viceCaptain: viceCaptainId!,
  );

  /// Собирает состав, удерживая инвариант повязок (решение kickoff 4b).
  ///
  /// Капитан, ушедший из старта, отдаёт повязку вице, а место вице пустеет:
  /// приложение не выбирает за пользователя, чьи очки удвоятся, — но и не
  /// запрещает перестановку, ради которой он сюда пришёл. Правило живёт в
  /// одном месте, потому что нарушить его может любая правка: и перестановка,
  /// и назначение второй повязки тому, кто уже носит первую.
  SquadDraft _with({
    required List<SquadPlayer> starters,
    required List<SquadPlayer> bench,
    required int? captainId,
    required int? viceCaptainId,
  }) {
    final ids = starters.map(_idOf).toSet();
    var captain = captainId;
    var vice = viceCaptainId;
    if (captain != null && !ids.contains(captain)) {
      captain = vice != null && ids.contains(vice) ? vice : null;
      vice = null;
    }
    if (vice != null && (!ids.contains(vice) || vice == captain)) vice = null;

    return SquadDraft._(
      starters: starters,
      bench: bench,
      captainId: captain,
      viceCaptainId: vice,
      isInherited: isInherited,
      origin: _origin,
    );
  }
}

/// Состав, каким его прислал сервер: с ним сравнивается «изменено».
@immutable
class _Origin {
  const _Origin({
    required this.starters,
    required this.bench,
    required this.captainId,
    required this.viceCaptainId,
  });

  /// Старт — множеством: порядка у него нет ни на экране, ни на проводе.
  final Set<int> starters;

  /// Скамейка — списком: её порядок и есть очередь автозамен.
  final List<int> bench;

  final int? captainId;
  final int? viceCaptainId;
}

/// Чем плоха стартовая одиннадцатка [starters]; `null` — годится.
SquadProblem? _formationProblem(List<SquadPlayer> starters) {
  final counts = <PositionEnum, int>{};
  for (final row in starters) {
    counts.update(row.player.position, (count) => count + 1, ifAbsent: () => 1);
  }
  if ((counts[PositionEnum.gk] ?? 0) != goalkeepersOnPitch) {
    return SquadProblem.goalkeeper;
  }
  if ((counts[PositionEnum.def] ?? 0) < minDefenders) {
    return SquadProblem.defenders;
  }
  if ((counts[PositionEnum.fwd] ?? 0) < minForwards) {
    return SquadProblem.forwards;
  }
  return null;
}

int _idOf(SquadPlayer row) => row.player.id;
