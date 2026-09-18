import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/squad_draft.dart';

/// Идентификаторы игроков по амплуа: вратари 1–2, защитники 3–7,
/// полузащитники 8–12, остальные (13–15) — нападающие: ровно состав §4.1
/// (2-5-5-3).
const _goalkeepers = [1, 2];
const _defenders = [3, 4, 5, 6, 7];
const _midfielders = [8, 9, 10, 11, 12];

PositionEnum _positionOf(int id) {
  if (_goalkeepers.contains(id)) return PositionEnum.gk;
  if (_defenders.contains(id)) return PositionEnum.def;
  if (_midfielders.contains(id)) return PositionEnum.mid;
  return PositionEnum.fwd;
}

SquadPlayer _row(
  int id, {
  required bool starter,
  int? benchOrder,
  bool captain = false,
  bool viceCaptain = false,
}) => SquadPlayer(
  player: PlayerShort(
    id: id,
    name: 'Игрок Номер$id',
    firstName: 'Игрок',
    lastName: 'Номер$id',
    position: _positionOf(id),
    photoUrlAvatar: '',
  ),
  club: null,
  isStarter: starter,
  benchOrder: benchOrder,
  isCaptain: captain,
  isViceCaptain: viceCaptain,
);

/// Состав из пятнадцати: [starters] выходят в старте, остальные — на скамейку
/// в порядке перечисления [bench].
Squad _squad({
  required List<int> starters,
  required List<int> bench,
  int captain = 8,
  int vice = 13,
  bool inherited = false,
}) => Squad(
  isInherited: inherited,
  rows: [
    for (final id in starters)
      _row(
        id,
        starter: true,
        captain: id == captain,
        viceCaptain: id == vice,
      ),
    for (final (index, id) in bench.indexed)
      _row(id, starter: false, benchOrder: index + 1),
  ],
);

/// Схема 4-4-2: вратарь 1, защитники 3–6, полузащитники 8–11, нападающие 13–14.
Squad _fourFourTwo() => _squad(
  starters: [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14],
  bench: [2, 7, 12, 15],
);

/// Схема 3-5-2: защитников ровно трое — минимум, который разрешает §4.1.
Squad _threeFiveTwo() => _squad(
  starters: [1, 3, 4, 5, 8, 9, 10, 11, 12, 13, 14],
  bench: [2, 6, 7, 15],
);

SquadDraft _draftOf(Squad squad) => SquadDraft.of(squad)!;

void main() {
  group('какой состав вообще правится', () {
    test('недособранный состав правке не подлежит', () {
      // `SquadWrite` требует ровно 11 и ровно 4: неполный состав сервер не
      // примет ни в каком виде, и обещать перестановки в нём нельзя.
      final squad = _squad(starters: [1, 3, 4], bench: [2]);

      expect(SquadDraft.of(squad), isNull);
    });

    test('пустого состава нет — правки нет', () {
      expect(SquadDraft.of(null), isNull);
      expect(SquadDraft.of(const Squad(rows: [], isInherited: false)), isNull);
    });

    test('скамейка читается в порядке автозамен, а не в порядке ответа', () {
      final squad = Squad(
        isInherited: false,
        rows: [
          for (final id in [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14])
            _row(id, starter: true),
          _row(15, starter: false, benchOrder: 4),
          _row(2, starter: false, benchOrder: 1),
          _row(12, starter: false, benchOrder: 3),
          _row(7, starter: false, benchOrder: 2),
        ],
      );

      expect(
        _draftOf(squad).bench.map((row) => row.player.id),
        [2, 7, 12, 15],
      );
    });

    test('нетронутый состав не считается изменённым', () {
      final draft = _draftOf(_fourFourTwo());

      expect(draft.isDirty, isFalse);
      expect(draft.problem, isNull);
      expect(draft.captainId, 8);
      expect(draft.viceCaptainId, 13);
    });
  });

  group('перестановка — обмен', () {
    test('запасной выходит в старт, стартовый садится на его место', () {
      // Место в очереди автозамен принадлежит месту, а не игроку: вышедший из
      // старта встаёт туда, откуда пришёл заменивший, а не в конец очереди.
      final draft = _draftOf(_fourFourTwo());

      final next = draft.swap(12, 9).draft;

      expect(next.starters.map((row) => row.player.id), contains(12));
      expect(next.starters.map((row) => row.player.id), isNot(contains(9)));
      expect(next.bench.map((row) => row.player.id), [2, 7, 9, 15]);
      expect(next.isDirty, isTrue);
    });

    test('двое из старта местами не меняются: мест у старта нет', () {
      final draft = _draftOf(_fourFourTwo());

      expect(draft.canSwap(3, 4), isFalse);
      expect(draft.swap(3, 4).draft.isDirty, isFalse);
    });

    test('обмен внутри скамейки меняет очередь автозамен', () {
      final draft = _draftOf(_fourFourTwo());

      final next = draft.swap(2, 15).draft;

      expect(next.bench.map((row) => row.player.id), [15, 7, 12, 2]);
      expect(next.isDirty, isTrue);
      // Старт не тронут: очередь запасных к нему отношения не имеет.
      expect(next.problem, isNull);
    });

    test('возврат правки снимает признак «изменено»', () {
      // Дифф — множество, а не последовательность: это правило бэкенда
      // (`transfers.py:267`), и экран не должен обещать иного.
      final draft = _draftOf(_fourFourTwo());

      final back = draft.swap(12, 9).draft.swap(9, 12).draft;

      expect(back.isDirty, isFalse);
    });
  });

  group('перестановка, ломающая схему, не принимается', () {
    test('второй вратарь в старт не выходит', () {
      final draft = _draftOf(_fourFourTwo());

      final outcome = draft.swap(2, 3);

      expect(outcome.refusal, SquadProblem.goalkeeper);
      expect(outcome.draft.isDirty, isFalse);
    });

    test('защитников не становится меньше трёх', () {
      final draft = _draftOf(_threeFiveTwo());

      final outcome = draft.swap(15, 3);

      expect(outcome.refusal, SquadProblem.defenders);
      expect(outcome.draft.isDirty, isFalse);
    });

    test('старт без нападающего не собирается', () {
      final draft = _draftOf(_fourFourTwo());

      // Первый нападающий уходит законно — минимум ещё выдержан.
      final one = draft.swap(7, 13);
      expect(one.refusal, isNull);

      final none = one.draft.swap(12, 14);

      expect(none.refusal, SquadProblem.forwards);
      expect(none.draft.isDirty, isTrue, reason: 'первая правка осталась');
    });
  });

  group('повязки', () {
    test('капитан, ушедший на скамейку, отдаёт повязку вице', () {
      final draft = _draftOf(_fourFourTwo());

      final next = draft.swap(12, 8).draft;

      expect(next.captainId, 13, reason: 'вице поднялся до капитана');
      expect(next.viceCaptainId, isNull);
      expect(next.problem, SquadProblem.viceCaptain);
    });

    test('вице, ушедший на скамейку, просто снимает повязку', () {
      final draft = _draftOf(_fourFourTwo());

      final next = draft.swap(15, 13).draft;

      expect(next.captainId, 8);
      expect(next.viceCaptainId, isNull);
      expect(next.problem, SquadProblem.viceCaptain);
    });

    test('капитан без вице оставляет команду без капитана', () {
      // Крайний случай: повязку передавать некому, и придумывать капитана за
      // пользователя нельзя — удваиваются ЕГО очки.
      final draft = _draftOf(_fourFourTwo()).swap(15, 13).draft;

      final next = draft.swap(12, 8).draft;

      expect(next.captainId, isNull);
      expect(next.problem, SquadProblem.captain);
    });

    test('назначение вице капитаном меняет повязки местами', () {
      final draft = _draftOf(_fourFourTwo());

      final next = draft.withCaptain(13);

      expect(next.captainId, 13);
      expect(next.viceCaptainId, 8);
      expect(next.problem, isNull);
    });

    test('повязка переезжает к третьему, второй остаётся при своей', () {
      final draft = _draftOf(_fourFourTwo());

      final next = draft.withCaptain(9);

      expect(next.captainId, 9);
      expect(next.viceCaptainId, 13);
      expect(next.isDirty, isTrue);
    });

    test('капитан и вице — всегда разные игроки', () {
      // Сервер требует этого явно (`lineup.py:383`), и отправить одного
      // человека дважды экран не должен уметь в принципе.
      final draft = _draftOf(_fourFourTwo());

      final next = draft.withViceCaptain(8);

      expect(next.viceCaptainId, 8);
      expect(next.captainId, 13, reason: 'бывший вице получил капитанскую');
    });
  });

  group('тело запроса', () {
    test('одиннадцать, четверо в очереди и обе повязки', () {
      final draft = _draftOf(_fourFourTwo()).swap(12, 9).draft;

      final body = draft.toWrite();

      expect(body.starters, hasLength(11));
      expect(body.starters, contains(12));
      expect(body.bench, [2, 7, 9, 15]);
      expect(body.captain, 8);
      expect(body.viceCaptain, 13);
    });
  });

  group('раскладка для поля', () {
    test('плашка наследования гаснет с первой правкой', () {
      final draft = _draftOf(
        _squad(
          starters: [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14],
          bench: [2, 7, 12, 15],
          inherited: true,
        ),
      );

      expect(draft.layout.isInherited, isTrue);
      expect(draft.swap(12, 9).draft.layout.isInherited, isFalse);
    });

    test('повязка на поле берётся из правки, а не из ответа сервера', () {
      final draft = _draftOf(_fourFourTwo()).withCaptain(9);

      expect(draft.layout.captainId, 9);
      expect(draft.layout.viceCaptainId, 13);
    });
  });
}
