import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/fantasy/data/squad_points.dart';

/// Расшифровка очков за тур: сходимость суммы с итогом (§4.3, §10).
///
/// Проверяется чистой структурой, без единого кадра: сходимость — правило
/// арифметики, а не вёрстки, и проверять её виджетами значило бы проверять
/// вёрстку вместо правила.
///
/// Та же формула проверена и со стороны сервера (`client_total` в
/// `backend/tests/test_fantasy_points_api.py`) об ЖИВОЙ ответ движка: здесь
/// сходимость на синтетике, там — на пересчитанном туре. Разойтись молча две
/// копии одной арифметики могут только так.
PlayerShort _player(int id, {String position = 'MID'}) => PlayerShort(
  id: id,
  name: 'Игрок $id',
  firstName: 'Игрок',
  lastName: '$id',
  position: PositionEnum.fromJson(position),
  photoUrlAvatar: '',
);

SquadPlayer _row(
  int id, {
  required bool starter,
  String position = 'MID',
  int? benchOrder,
  bool captain = false,
}) => SquadPlayer(
  player: _player(id, position: position),
  club: null,
  isStarter: starter,
  benchOrder: benchOrder,
  isCaptain: captain,
  isViceCaptain: false,
);

PointsEntry _entry(
  int id, {
  required int player,
  required int points,
  String rule = 'goal',
  bool voided = false,
}) => PointsEntry(
  id: id,
  player: _player(player),
  match: 1,
  ruleCode: rule,
  points: points,
  isVoided: voided,
);

RoundPoints _round({
  required List<SquadPlayer> rows,
  required List<PointsEntry> entries,
  Reckoning? reckoning,
  int? total,
  int? transferCost,
  PointsAdjustment? adjustment,
  ChipEnum? chip,
}) => RoundPoints(
  round: FantasyRoundShort(
    id: 1,
    round: 25,
    deadlineAt: DateTime.utc(2026, 9, 1, 12),
    status: FantasyRoundStatusEnum.valueFinal,
    fixtures: const [],
  ),
  team: const TeamRef(
    id: 7,
    name: 'Қыран',
    emblemSymbol: EmblemSymbolEnum.shield,
    emblemColor: EmblemColorEnum.gold,
  ),
  squad: Squad(rows: rows, isInherited: false),
  entries: entries,
  matches: const [],
  chip: chip,
  points: null,
  transferCost: transferCost,
  adjustment: adjustment,
  total: total,
  rank: null,
  reckoning: reckoning,
);

void main() {
  group('RoundBreakdown', () {
    test('сумма показанных строк сходится с итогом тура', () {
      // Тур со всем, что итог сдвигает: зачёт, удвоение капитана, отменённое
      // после VAR, штраф за трансферы и ручная корректировка.
      final rows = [
        _row(1, starter: true, position: 'GK', captain: true),
        _row(2, starter: true, position: 'DEF'),
        _row(3, starter: false, position: 'FWD', benchOrder: 1),
      ];
      final breakdown = RoundBreakdown.of(
        _round(
          rows: rows,
          entries: [
            _entry(1, player: 1, points: 6),
            _entry(2, player: 2, points: 4),
            // Отменённое после VAR: строка есть, в сумму не идёт.
            _entry(3, player: 2, points: 5, voided: true),
            // Скамейка заработала, но в зачёт не попала.
            _entry(4, player: 3, points: 9),
          ],
          reckoning: const Reckoning(
            counted: [1, 2],
            captain: 1,
            captainMultiplier: 2,
            substitutions: [],
          ),
          transferCost: 4,
          adjustment: const PointsAdjustment(
            code: 'manual_adjustment',
            points: -2,
          ),
          total: 10,
        ),
      );

      expect(breakdown.playerPoints, 10); // 6 + 4, отменённое и скамейка мимо
      expect(breakdown.captainBonus, 6); // капитан ×2 добавляет свои шесть
      expect(breakdown.transferCost, 4);
      expect(breakdown.adjustment, -2);
      // Главный критерий этапа: сложенное клиентом равно итогу сервера.
      expect(breakdown.total, breakdown.round.total);
    });

    test('очки капитана удвоены отдельной строкой, а не внутри его суммы', () {
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [_row(1, starter: true, captain: true)],
          entries: [_entry(1, player: 1, points: 7)],
          reckoning: const Reckoning(
            counted: [1],
            captain: 1,
            captainMultiplier: 2,
            substitutions: [],
          ),
          total: 14,
        ),
      );

      final captain = breakdown.lines.single;
      // У самого игрока — его собственные очки: человек, складывающий строки
      // вручную, должен увидеть в них семёрку правил, а не готовые
      // четырнадцать.
      expect(captain.points, 7);
      expect(captain.isCaptain, isTrue);
      expect(breakdown.captainBonus, 7);
      expect(breakdown.total, 14);
    });

    test('тройной капитан утраивает, и множитель приходит от сервера', () {
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [_row(1, starter: true, captain: true)],
          entries: [_entry(1, player: 1, points: 5)],
          reckoning: const Reckoning(
            counted: [1],
            captain: 1,
            captainMultiplier: 3,
            substitutions: [],
          ),
          chip: ChipEnum.tripleCaptain,
          total: 15,
        ),
      );

      expect(breakdown.lines.single.multiplier, 3);
      expect(breakdown.captainBonus, 10);
      expect(breakdown.total, 15);
    });

    test('повязка достаётся вице-капитану, если капитан не вышел на поле', () {
      // Сервер прислал капитаном игрока 2, хотя повязку человек вешал на 1:
      // клиент верит раскладу, а не флагу состава, — иначе удвоение показалось
      // бы на том, чьи очки на самом деле никто не удваивал.
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [
            _row(1, starter: true, captain: true),
            _row(2, starter: true),
          ],
          entries: [_entry(1, player: 2, points: 3)],
          reckoning: const Reckoning(
            counted: [1, 2],
            captain: 2,
            captainMultiplier: 2,
            substitutions: [],
          ),
          total: 6,
        ),
      );

      expect(breakdown.lines.where((line) => line.isCaptain).length, 1);
      expect(breakdown.lines.firstWhere((line) => line.isCaptain).player.id, 2);
      expect(breakdown.total, 6);
    });

    test('вышедший по автозамене помечен, а ушедший с поля — тоже', () {
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [
            _row(1, starter: true, position: 'FWD'),
            _row(2, starter: false, position: 'FWD', benchOrder: 1),
          ],
          entries: [_entry(1, player: 2, points: 6)],
          reckoning: const Reckoning(
            counted: [2],
            captain: null,
            captainMultiplier: 1,
            substitutions: [Substitution(playerOut: 1, playerIn: 2)],
          ),
          total: 6,
        ),
      );

      final byId = {for (final line in breakdown.lines) line.player.id: line};
      expect(byId[1]!.subRole, SubRole.wentOff);
      expect(byId[2]!.subRole, SubRole.cameOn);
      expect(byId[2]!.isCounted, isTrue);
      expect(breakdown.total, 6);
    });

    test('со «Скамейкой в дело» очки скамейки идут в зачёт', () {
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [
            _row(1, starter: true),
            _row(2, starter: false, benchOrder: 1),
          ],
          entries: [
            _entry(1, player: 1, points: 4),
            _entry(2, player: 2, points: 3),
          ],
          reckoning: const Reckoning(
            counted: [1, 2],
            captain: null,
            captainMultiplier: 1,
            substitutions: [],
          ),
          chip: ChipEnum.benchBoost,
          total: 7,
        ),
      );

      expect(breakdown.bench.single.isCounted, isTrue);
      expect(breakdown.total, 7);
    });

    test('не попавший в зачёт остаётся строкой с очками, а не исчезает', () {
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [
            _row(1, starter: true),
            _row(2, starter: false, benchOrder: 1),
          ],
          entries: [_entry(1, player: 2, points: 8)],
          reckoning: const Reckoning(
            counted: [1],
            captain: null,
            captainMultiplier: 1,
            substitutions: [],
          ),
          total: 0,
        ),
      );

      final benched = breakdown.bench.single;
      expect(benched.points, 8); // очки видно
      expect(benched.isCounted, isFalse); // и видно, что они не в зачёте
      expect(breakdown.total, 0);
    });

    test('без расклада тур считается неподведённым, а не нулевым', () {
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [_row(1, starter: true)],
          entries: [_entry(1, player: 1, points: 4)],
        ),
      );

      expect(breakdown.isCounted, isFalse);
      expect(breakdown.round.total, isNull);
    });
  });

  group('SquadPoints (поле очков, AC-6a.1)', () {
    test('сумма чисел зачёта на карточках равна очкам игроков в итоге', () {
      // Всё, что меняет число на карточке: тройной капитан, автозамена,
      // отменённое после VAR и запасной вне зачёта.
      final rows = [
        _row(1, starter: true, position: 'GK', captain: true),
        _row(2, starter: true, position: 'DEF'),
        _row(3, starter: false, position: 'DEF', benchOrder: 1),
        _row(4, starter: false, position: 'FWD', benchOrder: 2),
      ];
      final breakdown = RoundBreakdown.of(
        _round(
          rows: rows,
          entries: [
            _entry(1, player: 1, points: 5),
            _entry(2, player: 1, points: 3, voided: true),
            _entry(3, player: 2, points: 0),
            _entry(4, player: 3, points: 2),
            _entry(5, player: 4, points: 7),
          ],
          reckoning: const Reckoning(
            counted: [1, 3],
            captain: 1,
            captainMultiplier: 3,
            substitutions: [Substitution(playerOut: 2, playerIn: 3)],
          ),
        ),
      );
      final points = SquadPoints.of(breakdown);

      expect(points[1]!.value, 15); // 5 × 3, отменённое мимо
      expect(points[3]!.subRole, SubRole.cameOn);
      expect(points[2]!.subRole, SubRole.wentOff);
      expect(points[2]!.isDimmed, isTrue);
      // Запасной вне зачёта: свои очки видны, но приглушены.
      expect(points[4]!.value, 7);
      expect(points[4]!.isDimmed, isTrue);

      final countedSum = [
        for (final id in [1, 2, 3, 4])
          if (!points[id]!.isDimmed) points[id]!.value!,
      ].fold(0, (sum, value) => sum + value);
      expect(countedSum, breakdown.playerPoints + breakdown.captainBonus);
    });

    test('до первого пересчёта — прочерк у всех, приглушённых нет', () {
      final breakdown = RoundBreakdown.of(
        _round(
          rows: [
            _row(1, starter: true, captain: true),
            _row(2, starter: false, benchOrder: 1),
          ],
          entries: [_entry(1, player: 1, points: 4)],
        ),
      );
      final points = SquadPoints.of(breakdown);

      for (final id in [1, 2]) {
        expect(points[id]!.value, isNull);
        expect(points[id]!.isDimmed, isFalse);
      }
    });
  });
}
