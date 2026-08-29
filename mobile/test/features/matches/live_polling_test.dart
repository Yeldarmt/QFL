import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/features/matches/data/live_polling.dart';

import '../../support/fixtures.dart' as fixtures;

void main() {
  final playing = MatchList.fromJson(
    fixtures.match(id: 3, round: 2, status: 'live', isLive: true, minute: 12),
  );

  group('опрос живого счёта', () {
    test('счёт перечитывается на каждом тике', () async {
      final ticks = StreamController<void>();
      addTearDown(ticks.close);
      var calls = 0;

      final matches = pollLiveMatches(
        fetch: () async {
          calls++;
          return [playing];
        },
        ticks: ticks.stream,
      );
      final seen = <List<MatchList>>[];
      final subscription = matches.listen(seen.add);
      addTearDown(subscription.cancel);

      // Первый запрос уходит сразу: экран не должен ждать тридцать секунд,
      // чтобы узнать про идущий матч.
      await Future<void>.delayed(Duration.zero);
      expect(calls, 1);

      ticks.add(null);
      await Future<void>.delayed(Duration.zero);

      expect(calls, 2);
      expect(seen, hasLength(2));
    });

    test('неудачный опрос не роняет поток и не показывается пользователю',
        () async {
      // Живой счёт — надстройка над списком тура: экран, упавший из-за
      // неудачного опроса, потерял бы и то, что уже показывал.
      final ticks = StreamController<void>();
      addTearDown(ticks.close);
      var calls = 0;

      final seen = <List<MatchList>>[];
      final subscription = pollLiveMatches(
        fetch: () async {
          calls++;
          if (calls == 1) throw const ApiUnavailable();
          return [playing];
        },
        ticks: ticks.stream,
      ).listen(seen.add);
      addTearDown(subscription.cancel);

      await Future<void>.delayed(Duration.zero);
      expect(seen, isEmpty);

      ticks.add(null);
      await Future<void>.delayed(Duration.zero);

      expect(seen, hasLength(1));
    });

    test('отписка завершается, даже пока источник тиков открыт', () async {
      // Экран уходит с глаз раньше, чем закрывается тикер: подписка, которая
      // в этот момент не завершается, оставляет за собой висящий опрос.
      final ticks = StreamController<void>();
      addTearDown(ticks.close);

      final subscription = pollLiveMatches(
        fetch: () async => [playing],
        ticks: ticks.stream,
      ).listen((_) {});
      await Future<void>.delayed(Duration.zero);

      await subscription.cancel().timeout(const Duration(seconds: 2));
    });
  });

  group('тикер живого счёта', () {
    testWidgets('в фоне не тикает, а при возврате обновляет сразу',
        (tester) async {
      final ticker = LiveRefreshTicker(
        interval: const Duration(milliseconds: 50),
      );
      final ticks = <void>[];
      final subscription = ticker.ticks.listen(ticks.add);
      // Таймер тикера останавливается внутри теста: биндинг проверяет
      // отсутствие висящих таймеров раньше, чем сработает addTearDown.
      addTearDown(subscription.cancel);

      // Путь в фон проходит через промежуточные состояния — платформа
      // присылает именно такую цепочку, и AppLifecycleListener другую не
      // принимает.
      const [
        AppLifecycleState.inactive,
        AppLifecycleState.hidden,
        AppLifecycleState.paused,
      ].forEach(tester.binding.handleAppLifecycleStateChanged);
      await tester.pump(const Duration(milliseconds: 120));

      // Свёрнутое приложение счёт не читает: это трафик и батарея впустую.
      expect(ticks, isEmpty);

      const [
        AppLifecycleState.hidden,
        AppLifecycleState.inactive,
        AppLifecycleState.resumed,
      ].forEach(tester.binding.handleAppLifecycleStateChanged);
      await tester.pump();

      // Возврат из фона обновляет счёт немедленно: иначе пользователь смотрит
      // на устаревшие цифры до следующего срабатывания таймера.
      expect(ticks, hasLength(1));

      ticker.dispose();
    });

    testWidgets('на переднем плане тикает по расписанию', (tester) async {
      final ticker = LiveRefreshTicker(
        interval: const Duration(milliseconds: 50),
      );
      final ticks = <void>[];
      final subscription = ticker.ticks.listen(ticks.add);
      // Таймер тикера останавливается внутри теста: биндинг проверяет
      // отсутствие висящих таймеров раньше, чем сработает addTearDown.
      addTearDown(subscription.cancel);

      await tester.pump(const Duration(milliseconds: 120));

      expect(ticks, hasLength(2));

      ticker.dispose();
    });
  });
}
