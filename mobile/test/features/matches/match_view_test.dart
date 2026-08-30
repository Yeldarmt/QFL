import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/matches/data/match_view.dart';

import '../../support/fixtures.dart' as fixtures;

/// Разбор матча — правила игры, а не оформление, поэтому проверяются без
/// единого кадра.
///
/// Два случая живьём недостижимы и живут только здесь: отменённых после VAR
/// событий в базе сезона нет ни одного из 2845, а идущих матчей на момент
/// разработки нет вовсе (проверено 2026-08-30). Пропустить их значило бы
/// отдать §4.3 без единой проверки.
void main() {
  const homeId = 1;
  const awayId = 2;

  MatchDetail build({
    List<Map<String, Object?>> events = const [],
    List<Map<String, Object?>> lineups = const [],
    List<Map<String, Object?>> players = const [],
    int? homeScore = 1,
    int? awayScore = 1,
  }) =>
      MatchDetail.fromJson(
        fixtures.matchDetail(
          id: 1,
          homeScore: homeScore,
          awayScore: awayScore,
          events: events,
          lineups: lineups,
          players: players,
        ),
      );

  group('таймлайн', () {
    test('события идут по минутам с именем игрока, а не с идентификатором',
        () {
      final match = build(
        players: [
          fixtures.matchPlayer(id: 40, name: 'Асхат Тағыберген'),
          fixtures.matchPlayer(id: 21, name: 'Данил Устименко'),
        ],
        events: [
          fixtures.matchEvent(
            id: 2,
            type: 'yellow_card',
            minute: 27,
            teamId: homeId,
            playerId: 21,
          ),
          fixtures.matchEvent(
            id: 1,
            type: 'goal',
            minute: 16,
            teamId: awayId,
            playerId: 40,
          ),
        ],
      );

      final timeline = matchTimeline(match);

      expect(
        timeline.map((entry) => entry.event.minute),
        [16, 27],
        reason: 'порядок ленты задают минуты, а не порядок ответа',
      );
      expect(timeline.first.player?.name, 'Асхат Тағыберген');
      expect(timeline.first.side, MatchSide.away);
      expect(timeline.last.side, MatchSide.home);
    });

    test('события одной минуты сохраняют порядок бэкенда', () {
      // Двойная замена на одной минуте в данных сезона встречается, и
      // перестановка местами читалась бы как разные замены при каждом
      // открытии экрана: `List.sort` устойчивости не обещает.
      final match = build(
        players: [
          for (var id = 1; id <= 6; id++)
            fixtures.matchPlayer(id: id, name: 'Ойыншы $id'),
        ],
        events: [
          for (var index = 0; index < 4; index++)
            fixtures.matchEvent(
              id: index + 1,
              type: 'substitution',
              minute: 63,
              teamId: homeId,
              playerId: index + 1,
              relatedPlayerId: 6,
            ),
        ],
      );

      expect(
        matchTimeline(match).map((entry) => entry.event.id),
        [1, 2, 3, 4],
      );
    });

    test('у замены видно и ушедшего, и вышедшего', () {
      final match = build(
        players: [
          fixtures.matchPlayer(id: 10, name: 'Бастапқы ойыншы'),
          fixtures.matchPlayer(id: 20, name: 'Ауыстырушы'),
        ],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'substitution',
            minute: 63,
            teamId: homeId,
            playerId: 10,
            relatedPlayerId: 20,
          ),
        ],
      );

      final entry = matchTimeline(match).single;

      // `player` — ушедший, `related_player` — вышедший
      // (`apps/matches/models.py`). Перепутанные местами, они показали бы,
      // что стартовый игрок вышел на замену самому себе.
      expect(entry.player?.name, 'Бастапқы ойыншы');
      expect(entry.substituteIn?.name, 'Ауыстырушы');
    });

    test('у гола показывается ассистент, а не пропустивший вратарь', () {
      final match = build(
        players: [
          fixtures.matchPlayer(id: 40, name: 'Автор голы'),
          fixtures.matchPlayer(id: 42, name: 'Голдық пас'),
          fixtures.matchPlayer(id: 23, name: 'Қақпашы', position: 'GK'),
        ],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'goal',
            minute: 16,
            teamId: homeId,
            playerId: 40,
            assistPlayerId: 42,
            relatedPlayerId: 23,
          ),
        ],
      );

      final entry = matchTimeline(match).single;

      // `related_player` у гола — вратарь соперника: показать его рядом с
      // автором значило бы приписать гол чужому вратарю.
      expect(entry.assist?.name, 'Голдық пас');
      expect(entry.substituteIn, isNull);
    });

    test('игрок вне справочника матча не роняет ленту', () {
      // Событие резолвится мимо заявки (`resolve_event_player`), поэтому
      // «игрок события всегда в справочнике» — наблюдение, а не гарантия.
      final match = build(
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'goal',
            minute: 16,
            teamId: homeId,
            playerId: 999,
          ),
        ],
      );

      expect(matchTimeline(match).single.player, isNull);
    });

    test('отменённое VAR событие остаётся в ленте', () {
      final match = build(
        players: [fixtures.matchPlayer(id: 40, name: 'Автор голы')],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'goal',
            minute: 16,
            teamId: homeId,
            playerId: 40,
            isVoided: true,
          ),
        ],
      );

      // §4.3: отменённый гол не удаляется — иначе непонятно, почему счёт не
      // изменился.
      expect(matchTimeline(match).single.event.isVoided, isTrue);
    });
  });

  group('сводка', () {
    test('гол в свои ворота засчитывается сопернику', () {
      // Правило проверено на всех 176 сыгранных матчах сезона: подсчёт по
      // нему совпал со счётом матча без единого расхождения. Считать автогол
      // своей команде значило бы разойтись со счётом в шапке того же экрана.
      final match = build(
        homeScore: 0,
        players: [fixtures.matchPlayer(id: 5, name: 'Өз қақпасына')],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'own_goal',
            minute: 30,
            teamId: homeId,
            playerId: 5,
          ),
        ],
      );

      expect(tallyFor(match, MatchSide.home).goals, 0);
      expect(tallyFor(match, MatchSide.away).goals, 1);
    });

    test('пенальти в игре считается голом, незабитый — нет', () {
      final match = build(
        players: [fixtures.matchPlayer(id: 5, name: 'Пенальти')],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'penalty_goal',
            minute: 30,
            teamId: homeId,
            playerId: 5,
          ),
          fixtures.matchEvent(
            id: 2,
            type: 'penalty_missed',
            minute: 70,
            teamId: homeId,
            playerId: 5,
          ),
        ],
      );

      expect(tallyFor(match, MatchSide.home).goals, 1);
    });

    test('вторая жёлтая — это и предупреждение, и удаление', () {
      final match = build(
        players: [fixtures.matchPlayer(id: 5, name: 'Екі сары')],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'second_yellow',
            minute: 80,
            teamId: awayId,
            playerId: 5,
          ),
        ],
      );

      final away = tallyFor(match, MatchSide.away);

      // Источник отдаёт её отдельным событием, а не парой «жёлтая + красная»
      // (`apps/matches/models.py`): считать её только красной значило бы
      // потерять карточку в сводке.
      expect(away.yellowCards, 1);
      expect(away.redCards, 1);
    });

    test('отменённое событие не попадает в сводку', () {
      final match = build(
        players: [fixtures.matchPlayer(id: 5, name: 'Автор голы')],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'goal',
            minute: 16,
            teamId: homeId,
            playerId: 5,
            isVoided: true,
          ),
        ],
      );

      expect(tallyFor(match, MatchSide.home).goals, 0);
    });
  });

  group('составы', () {
    MatchDetail withLineup() => build(
          players: [
            fixtures.matchPlayer(id: 1, name: 'Қақпашы', position: 'GK'),
            fixtures.matchPlayer(id: 2, name: 'Қорғаушы', position: 'DEF'),
            fixtures.matchPlayer(id: 3, name: 'Шабуылшы', position: 'FWD'),
            fixtures.matchPlayer(id: 4, name: 'Ауыстырушы'),
          ],
          lineups: [
            fixtures.lineupSlot(
              id: 1,
              teamId: homeId,
              playerId: 3,
              isStarter: true,
              position: 'FWD',
            ),
            fixtures.lineupSlot(
              id: 2,
              teamId: homeId,
              playerId: 1,
              isStarter: true,
              position: 'GK',
            ),
            fixtures.lineupSlot(
              id: 3,
              teamId: homeId,
              playerId: 2,
              isStarter: true,
              position: 'DEF',
            ),
            fixtures.lineupSlot(
              id: 4,
              teamId: homeId,
              playerId: 4,
              isStarter: false,
            ),
            fixtures.lineupSlot(
              id: 5,
              teamId: awayId,
              playerId: 1,
              isStarter: true,
              position: 'GK',
            ),
          ],
          events: [
            fixtures.matchEvent(
              id: 1,
              type: 'substitution',
              minute: 63,
              teamId: homeId,
              playerId: 3,
              relatedPlayerId: 4,
            ),
          ],
        );

    test('старт идёт от ворот к атаке, а не по алфавиту кодов', () {
      final lineup = lineupFor(withLineup(), MatchSide.home);

      // Бэкенд сортирует по коду амплуа: DEF, FWD, GK, MID.
      expect(
        lineup.starters.map((group) => group.$1),
        [PositionEnum.gk, PositionEnum.def, PositionEnum.fwd],
      );
    });

    test('запас отделён от старта', () {
      final lineup = lineupFor(withLineup(), MatchSide.home);

      expect(lineup.substitutes.single.player?.name, 'Ауыстырушы');
    });

    test('в составе видно, кто вышел и кто ушёл, и на какой минуте', () {
      final lineup = lineupFor(withLineup(), MatchSide.home);

      final leaving = lineup.starters
          .expand((group) => group.$2)
          .firstWhere((entry) => entry.player?.id == 3);
      expect(leaving.cameOffAt, 63);
      expect(leaving.cameOnAt, isNull);

      expect(lineup.substitutes.single.cameOnAt, 63);
    });

    test('состав гостей не смешивается с составом хозяев', () {
      final match = withLineup();

      expect(lineupFor(match, MatchSide.away).substitutes, isEmpty);
      expect(
        lineupFor(match, MatchSide.away).starters.single.$2.length,
        1,
      );
    });

    test('у матча без заявок состав пуст, а не наполовину собран', () {
      expect(lineupFor(build(), MatchSide.home).isEmpty, isTrue);
    });
  });
}
