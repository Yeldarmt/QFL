import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/match_result.dart';
import 'package:qfl/features/fantasy/data/club_battle.dart';

import '../../support/fixtures.dart';

/// Разбор ответа битвы клубов — без единого кадра (неделя 12).
///
/// Здесь проверяется то, что экран НЕ должен считать сам: своя встреча, исход
/// глазами своего клуба, клуб, которого нет в справочнике. Раскладка и подписи
/// — в `club_battle_screen_test.dart`, сам расчёт встречи — на бэкенде
/// (`backend/tests/test_fantasy_club_battle.py`).
void main() {
  final kairat = Team.fromJson(team(1, 'Қайрат', shortName: 'Қайрат'));
  final astana = Team.fromJson(team(2, 'Астана', shortName: 'Астана'));
  final tobol = Team.fromJson(team(3, 'Тобыл', shortName: 'Тобыл'));
  final aktobe = Team.fromJson(team(4, 'Ақтөбе', shortName: 'Ақтөбе'));
  final clubs = [kairat, astana, tobol, aktobe];

  ClubMeeting meeting({
    required int match,
    required int home,
    required int away,
    required OutcomeEnum outcome,
    int? homeAverage = 52,
    int? awayAverage = 38,
    int homeFans = 12,
    int awayFans = 9,
  }) => ClubMeeting(
    match: match,
    home: ClubSide(club: home, average: homeAverage, fans: homeFans),
    away: ClubSide(club: away, average: awayAverage, fans: awayFans),
    outcome: outcome,
  );

  RoundClubBattle battle({
    required List<ClubMeeting> meetings,
    int? myClub = 1,
    int threshold = 5,
  }) => RoundClubBattle(
    round: 25,
    myClub: myClub,
    threshold: threshold,
    meetings: meetings,
  );

  group('BattleRound.of', () {
    test('своя встреча вынимается из списка, остальные остаются', () {
      final round = BattleRound.of(
        battle: battle(
          meetings: [
            meeting(match: 10, home: 3, away: 4, outcome: OutcomeEnum.draw),
            meeting(match: 11, home: 1, away: 2, outcome: OutcomeEnum.home),
          ],
        ),
        clubs: clubs,
      );

      expect(round.mine?.match, 11);
      expect(round.myClub?.id, 1);
      expect(round.others.map((meeting) => meeting.match), [10]);
    });

    test('клуб болельщика найден и в гостях, а не только дома', () {
      final round = BattleRound.of(
        battle: battle(
          meetings: [
            meeting(match: 11, home: 2, away: 1, outcome: OutcomeEnum.away),
          ],
        ),
        clubs: clubs,
      );

      expect(round.mine?.match, 11);
    });

    test('клуб не выбран: своей встречи нет, остальные показываются все', () {
      final round = BattleRound.of(
        battle: battle(
          myClub: null,
          meetings: [
            meeting(match: 10, home: 3, away: 4, outcome: OutcomeEnum.draw),
            meeting(match: 11, home: 1, away: 2, outcome: OutcomeEnum.home),
          ],
        ),
        clubs: clubs,
      );

      expect(round.myClub, isNull);
      expect(round.mine, isNull);
      expect(round.others, hasLength(2));
    });

    test('встреча с клубом вне справочника выбрасывается целиком', () {
      final round = BattleRound.of(
        battle: battle(
          meetings: [
            meeting(match: 10, home: 3, away: 99, outcome: OutcomeEnum.home),
            meeting(match: 11, home: 1, away: 2, outcome: OutcomeEnum.home),
          ],
        ),
        clubs: clubs,
      );

      expect(round.others, isEmpty);
      expect(round.mine?.match, 11);
    });

    test('свой клуб вне справочника: подписать его нечем', () {
      final round = BattleRound.of(
        battle: battle(
          myClub: 99,
          meetings: [
            meeting(match: 11, home: 1, away: 2, outcome: OutcomeEnum.home),
          ],
        ),
        clubs: clubs,
      );

      expect(round.myClub, isNull);
      expect(round.mine, isNull);
      expect(round.others, hasLength(1));
    });

    test('порог едет дальше числом: им объясняется отказ', () {
      final round = BattleRound.of(
        battle: battle(threshold: 7, meetings: const []),
        clubs: clubs,
      );

      expect(round.threshold, 7);
      expect(round.round, 25);
    });
  });

  group('BattleMeeting.resultFor', () {
    /// Встреча 1:2, разобранная так же, как её разбирает экран.
    BattleMeeting parsed(OutcomeEnum outcome, {bool withAverages = false}) {
      final counted = withAverages || outcome == OutcomeEnum.home;
      return BattleRound.of(
        battle: battle(
          meetings: [
            meeting(
              match: 11,
              home: 1,
              away: 2,
              outcome: outcome,
              homeAverage: counted ? 52 : null,
              awayAverage: counted ? 38 : null,
            ),
          ],
        ),
        clubs: clubs,
      ).mine!;
    }

    test('победа хозяев читается победой у них и поражением у гостей', () {
      final game = parsed(OutcomeEnum.home);

      expect(game.resultFor(1), MatchResult.win);
      expect(game.resultFor(2), MatchResult.loss);
    });

    test('победа гостей читается зеркально', () {
      final game = parsed(OutcomeEnum.away);

      expect(game.resultFor(1), MatchResult.loss);
      expect(game.resultFor(2), MatchResult.win);
    });

    test('ничья одинакова с обеих сторон', () {
      final game = parsed(OutcomeEnum.draw);

      expect(game.resultFor(1), MatchResult.draw);
      expect(game.resultFor(2), MatchResult.draw);
    });

    test('несыгранный тур и несостоявшаяся встреча исхода не дают', () {
      for (final outcome in [OutcomeEnum.upcoming, OutcomeEnum.skipped]) {
        expect(parsed(outcome).resultFor(1), isNull, reason: outcome.name);
      }
    });

    test('несостоявшаяся встреча в зачёт не идёт, хотя средние у неё есть', () {
      // Бэкенд считает средние по сыгравшим и только потом отбрасывает встречу
      // по порогу, поэтому `average` у неё непустой. Экран обязан различать эти
      // два состояния сам.
      final skipped = parsed(OutcomeEnum.skipped, withAverages: true);

      expect(skipped.isCounted, isFalse);
      expect(skipped.home.average, isNotNull);
      expect(parsed(OutcomeEnum.upcoming).isCounted, isFalse);
      expect(parsed(OutcomeEnum.home).isCounted, isTrue);
      expect(parsed(OutcomeEnum.draw).isCounted, isTrue);
    });

    test('чужой клуб исхода этой встречи не получает', () {
      final game = parsed(OutcomeEnum.home);

      expect(game.resultFor(3), isNull);
      expect(game.sideOf(3), isNull);
      expect(game.sideOf(1)?.fans, 12);
      expect(game.sideOf(2)?.average, 38);
    });
  });

  group('battleStandings', () {
    ClubBattleRow row(int club, int place) => ClubBattleRow(
      club: club,
      place: place,
      played: 3,
      won: 2,
      drawn: 0,
      lost: 1,
      points: 6,
      averageTotal: 140,
    );

    test('порядок сервера сохраняется', () {
      final rows = battleStandings(
        rows: [row(2, 1), row(1, 2), row(3, 3)],
        clubs: clubs,
      );

      expect(rows.map((standing) => standing.club.id), [2, 1, 3]);
      expect(rows.first.row.place, 1);
    });

    test('строка клуба вне справочника пропускается', () {
      final rows = battleStandings(
        rows: [row(99, 1), row(1, 2)],
        clubs: clubs,
      );

      expect(rows.map((standing) => standing.club.id), [1]);
    });
  });
}
