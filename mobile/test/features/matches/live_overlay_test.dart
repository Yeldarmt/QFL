import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/matches/data/live_overlay.dart';

import '../../support/fixtures.dart' as fixtures;

void main() {
  MatchList decode(Map<String, Object?> json) => MatchList.fromJson(json);

  final scheduled = decode(fixtures.match(id: 1, round: 2));
  final finished = decode(
    fixtures.match(
      id: 2,
      round: 2,
      status: 'finished',
      homeScore: 1,
      awayScore: 0,
    ),
  );
  final playing = decode(
    fixtures.match(id: 3, round: 2, status: 'live', isLive: true, minute: 12),
  );

  group('наложение живого счёта', () {
    test('идущий матч поднимается наверх списка (§2.1)', () {
      final shown = applyLiveOverlay([scheduled, finished, playing], []);

      expect(shown.first.id, playing.id);
      expect(shown.map((match) => match.id), [3, 1, 2]);
    });

    test('счёт из /matches/live/ заменяет счёт из списка тура', () {
      final fresher = decode(
        fixtures.match(
          id: 3,
          round: 2,
          status: 'live',
          isLive: true,
          minute: 57,
          homeScore: 2,
          awayScore: 1,
        ),
      );

      final shown = applyLiveOverlay([scheduled, playing], [fresher]);

      expect(shown.first.minute, 57);
      expect(shown.first.homeScore, 2);
    });

    test('чужой тур в список не подмешивается', () {
      // Пользователь выбрал тур: матч соседнего тура выглядел бы ошибкой.
      final otherRound = decode(
        fixtures.match(id: 99, round: 7, status: 'live', isLive: true),
      );

      final shown = applyLiveOverlay([scheduled], [otherRound]);

      expect(shown.map((match) => match.id), [1]);
    });

    test('порядок из кеша тот же, что онлайн', () {
      // Признак берётся из данных, а не из факта ответа /matches/live/:
      // офлайн-экран обязан расставить матчи так же.
      final shown = applyLiveOverlay([scheduled, playing, finished], []);

      expect(shown.map((match) => match.id), [3, 1, 2]);
    });
  });
}
