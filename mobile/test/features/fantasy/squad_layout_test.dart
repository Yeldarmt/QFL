import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';

SquadPlayer _row({
  required int id,
  required PositionEnum position,
  bool starter = true,
  int? benchOrder,
  bool captain = false,
}) => SquadPlayer(
  player: PlayerShort(
    id: id,
    name: 'Игрок $id',
    firstName: 'Игрок',
    lastName: 'Номер$id',
    position: position,
    photoUrlAvatar: '',
  ),
  club: null,
  isStarter: starter,
  benchOrder: benchOrder,
  isCaptain: captain,
  isViceCaptain: false,
);

void main() {
  test('состава нет — раскладка пуста, а не сломана', () {
    // У нового пользователя команда уже есть, а состава ещё нет: это первое
    // состояние поля, а не сбой.
    final layout = SquadLayout.of(null);

    expect(layout.isEmpty, isTrue);
    expect(layout.filled, 0);
    expect(layout.starters, isEmpty);
    expect(layout.bench, isEmpty);
    expect(layout.isInherited, isFalse);
  });

  test('старт группируется от ворот к атаке, а не по алфавиту', () {
    // Бэкенд отдаёт амплуа кодами, то есть в алфавитном порядке DEF, FWD, GK,
    // MID — читать состав в нём нельзя.
    final layout = SquadLayout.of(
      Squad(
        rows: [
          _row(id: 1, position: PositionEnum.fwd),
          _row(id: 2, position: PositionEnum.gk),
          _row(id: 3, position: PositionEnum.def),
          _row(id: 4, position: PositionEnum.mid),
        ],
        isInherited: false,
      ),
    );

    expect(
      layout.starters.map((group) => group.$1),
      [PositionEnum.gk, PositionEnum.def, PositionEnum.mid, PositionEnum.fwd],
    );
  });

  test('скамейка идёт в порядке автозамены, а не в порядке ответа', () {
    // Порядок решает, кто выйдет вместо не сыгравшего (§4.1), — перепутай
    // его, и очки достанутся не тому игроку.
    final layout = SquadLayout.of(
      Squad(
        rows: [
          _row(
            id: 1,
            position: PositionEnum.mid,
            starter: false,
            benchOrder: 3,
          ),
          _row(
            id: 2,
            position: PositionEnum.def,
            starter: false,
            benchOrder: 1,
          ),
          _row(
            id: 3,
            position: PositionEnum.fwd,
            starter: false,
            benchOrder: 2,
          ),
        ],
        isInherited: false,
      ),
    );

    expect(layout.bench.map((row) => row.player.id), [2, 3, 1]);
  });

  test('вратарь скамейки без номера очереди встаёт в конец', () {
    // `bench_order` пуст у вратаря: он выходит только вместо вратаря и в
    // общую очередь не встаёт. В начале списка он обещал бы первую замену.
    final layout = SquadLayout.of(
      Squad(
        rows: [
          _row(id: 1, position: PositionEnum.gk, starter: false),
          _row(
            id: 2,
            position: PositionEnum.def,
            starter: false,
            benchOrder: 1,
          ),
        ],
        isInherited: false,
      ),
    );

    expect(layout.bench.map((row) => row.player.id), [2, 1]);
  });

  test('счётчик считает и старт, и скамейку', () {
    final layout = SquadLayout.of(
      Squad(
        rows: [
          _row(id: 1, position: PositionEnum.gk),
          _row(
            id: 2,
            position: PositionEnum.def,
            starter: false,
            benchOrder: 1,
          ),
        ],
        isInherited: true,
      ),
    );

    expect(layout.filled, 2);
    expect(layout.isEmpty, isFalse);
    expect(layout.isInherited, isTrue);
  });

  test('размеры состава совпадают с теми, что примет бэкенд', () {
    // `SquadWriteSerializer` требует ровно 11 и ровно 4; разойдись числа —
    // экран обещал бы состав, который сервер отклонит.
    expect(startersSize, 11);
    expect(benchSize, 4);
    expect(startersSize + benchSize, squadSize);
  });
}
