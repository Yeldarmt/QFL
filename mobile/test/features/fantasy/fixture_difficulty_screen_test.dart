import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fantasy_nav.dart';
import '../../support/fixtures.dart' as fixtures;

/// Сетка сложности соперника (FDR), неделя 12b, этап 1.
///
/// Проверяются критерии приёмки этапа: видны ли все клубы серии на полосу
/// туров, листается ли полоса кнопками, показана ли легенда из `/config/`,
/// объясняет ли экран отказ загрузки, читаются ли подписи на русском и стоит
/// ли вход в сетку на доме фэнтези. Сам разбор пар в соперников и покраска —
/// предмет `round_opponents_test.dart`/`opponent_label_test.dart`, здесь не
/// повторяется.
const _seriesPath = '/api/v1/fantasy/series/current/';
const _teamsPath = '/api/v1/teams/';
const _configPath = '/api/v1/config/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

/// Серия из четырёх туров: полоса 1 — туры 1–3, полоса 2 — тур 4 один.
Map<String, Object?> _series() => fixtures.fantasySeries(
  rounds: [
    fixtures.fantasyRound(
      id: 1,
      round: 1,
      fixtures: [
        // «Қайрат» дома против «Астаны»: хозяину тяжело (4), гостю легко (2).
        fixtures.roundFixture(
          id: 1,
          home: 1,
          away: 2,
          homeDifficulty: 4,
          awayDifficulty: 2,
        ),
        // «Ордабасы» в этом туре не играет — в его строке должен быть прочерк.
      ],
    ),
    fixtures.fantasyRound(
      id: 2,
      round: 2,
      fixtures: [
        fixtures.roundFixture(
          id: 2,
          home: 3,
          away: 1,
          homeDifficulty: 1,
          awayDifficulty: 5,
        ),
      ],
    ),
    fixtures.fantasyRound(
      id: 3,
      round: 3,
      fixtures: [
        fixtures.roundFixture(
          id: 3,
          home: 2,
          away: 3,
          homeDifficulty: 3,
          awayDifficulty: 3,
        ),
      ],
    ),
    fixtures.fantasyRound(
      id: 4,
      round: 4,
      fixtures: [
        fixtures.roundFixture(
          id: 4,
          home: 1,
          away: 3,
          homeDifficulty: 2,
          awayDifficulty: 4,
        ),
      ],
    ),
  ],
);

/// Та же серия, но с одним туром — полоса ровно одна, кнопок листания нет.
Map<String, Object?> _shortSeries() => fixtures.fantasySeries(
  rounds: [
    fixtures.fantasyRound(
      id: 1,
      round: 1,
      fixtures: [
        fixtures.roundFixture(id: 1, home: 1, away: 2),
      ],
    ),
  ],
);

FakeBackend _backend({Map<String, Object?>? series}) => FakeBackend({
  _seriesPath: series ?? _series(),
  _teamsPath: [
    fixtures.team(1, 'Қайрат'),
    fixtures.team(2, 'Астана'),
    fixtures.team(3, 'Ордабасы'),
  ],
  _configPath: fixtures.config(
    difficulty: [
      fixtures.difficultyLevel(level: 1, name: 'Өте жеңіл', color: '#69DB7C'),
      fixtures.difficultyLevel(level: 2, name: 'Жеңіл', color: '#94D82D'),
      fixtures.difficultyLevel(level: 3, name: 'Орташа', color: '#ADB5BD'),
      fixtures.difficultyLevel(level: 4, name: 'Қиын', color: '#F03E3E'),
      fixtures.difficultyLevel(level: 5, name: 'Өте қиын', color: '#80072D'),
    ],
  ),
});

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  String? language,
}) async {
  await pumpApp(tester, backend: backend, tokens: _tokens, language: language);
  // Адресом, а не тапами по дому: вход с дома проверяется своим тестом, для
  // остальных путь к экрану — предусловие, а не предмет.
  GoRouter.of(
    tester.element(find.byType(Scaffold).first),
  ).go(AppRoutes.fantasyFixtures);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('сетка показывает всех клубов и соперника первой полосы', (
    tester,
  ) async {
    await _open(tester, _backend());

    expect(find.text('1-тур'), findsOneWidget);
    expect(find.text('2-тур'), findsOneWidget);
    expect(find.text('3-тур'), findsOneWidget);
    expect(find.text('4-тур'), findsNothing, reason: 'тур 4 — вторая полоса');

    expect(find.text('Қайрат'), findsOneWidget);
    expect(find.text('Астана'), findsOneWidget);
    expect(find.text('Ордабасы'), findsOneWidget);

    // «Қайрат» дома с «Астаной» в туре 1: сложность хозяина — 4. Числом «4»
    // легенда красит и свой уровень шкалы — сверяем плашку именно в клетке
    // соперника, а не число где угодно на экране.
    final kairatOpponent = find.ancestor(
      of: find.text('Астана (Ү)'),
      matching: find.byType(OpponentLabel),
    );
    expect(kairatOpponent, findsOneWidget);
    expect(
      find.descendant(of: kairatOpponent, matching: find.text('4')),
      findsOneWidget,
    );

    // «Ордабасы» в туре 1 не играет — прочерк, а не пустая клетка.
    expect(find.text('—'), findsWidgets);
  });

  testWidgets('легенда называет уровни шкалы из /config/', (tester) async {
    await _open(tester, _backend());

    expect(find.text('Жеңіл'), findsOneWidget);
    expect(find.text('Өте қиын'), findsOneWidget);
  });

  testWidgets('«Келесі турлар» открывает вторую полосу', (tester) async {
    await _open(tester, _backend());

    final next = find.widgetWithText(OutlinedButton, 'Келесі турлар');
    final previous = find.widgetWithText(OutlinedButton, 'Алдыңғы турлар');
    expect(tester.widget<OutlinedButton>(previous).onPressed, isNull);

    await tester.tap(next);
    await tester.pumpAndSettle();

    expect(find.text('4-тур'), findsOneWidget);
    expect(find.text('1-тур'), findsNothing);
    expect(tester.widget<OutlinedButton>(previous).onPressed, isNotNull);
    expect(tester.widget<OutlinedButton>(next).onPressed, isNull);
  });

  testWidgets('туров меньше полосы — кнопок листания нет', (tester) async {
    await _open(tester, _backend(series: _shortSeries()));

    expect(find.text('1-тур'), findsOneWidget);
    expect(find.widgetWithText(OutlinedButton, 'Келесі турлар'), findsNothing);
    expect(
      find.widgetWithText(OutlinedButton, 'Алдыңғы турлар'),
      findsNothing,
    );
  });

  testWidgets('подписи читаются на русском', (tester) async {
    await _open(tester, _backend(), language: 'ru');

    expect(find.text('Сложность соперника'), findsOneWidget);
    expect(find.text('Следующие туры'), findsOneWidget);
  });

  testWidgets('сети нет — экран объясняет отказ', (tester) async {
    await _open(tester, _backend()..offline = true);

    expect(find.text('Байланыс жоқ'), findsWidgets);
    expect(find.text('Қайрат'), findsNothing);
  });

  testWidgets('вход в сетку стоит на доме фэнтези', (tester) async {
    tester.view.physicalSize = const Size(900, 3600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    final backend = _backend();
    backend.responses['/api/v1/fantasy/my-team/'] = {
      'id': 7,
      'name': 'Менің командам',
      'series': 1,
      'budget_left': '2.0',
      'chips_used': <String, int>{},
      'emblem_symbol': 'shield',
      'emblem_color': 'gold',
      'round': fixtures.fantasyRound(
        id: 4,
        round: 4,
        deadlineAt: '2026-09-22T12:00:00.000Z',
        status: 'upcoming',
      ),
      'squad': null,
      'free_transfers': 1,
      'transfer_baseline': <int>[],
      'chip': null,
    };

    await pumpApp(
      tester,
      backend: backend,
      tokens: _tokens,
      now: () => DateTime.utc(2026, 9, 15, 12),
    );
    await openFantasyTab(tester);

    await tester.scrollUntilVisible(find.text('Қарсылас қиындығы'), 200);
    await tester.tap(find.text('Қарсылас қиындығы'));
    await tester.pumpAndSettle();

    expect(find.text('1-тур'), findsOneWidget);
  });
}
