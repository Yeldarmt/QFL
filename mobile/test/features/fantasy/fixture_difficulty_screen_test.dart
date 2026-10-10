import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_providers.dart';
import 'package:qfl/features/fantasy/widgets/fixture_cell.dart';
import 'package:qfl/l10n/app_l10n.dart';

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

/// Цвета шкалы из [_backend]: по ним считается контраст текста.
const _scaleColors = [
  '#69DB7C',
  '#94D82D',
  '#ADB5BD',
  '#F03E3E',
  '#80072D',
];

/// Заливка плашки в [cell].
Color? _fill(WidgetTester tester, Finder cell) {
  final box = tester.widget<DecoratedBox>(
    find.descendant(of: cell, matching: find.byType(DecoratedBox)).first,
  );
  return (box.decoration as BoxDecoration).color;
}

double _contrast(Color a, Color b) {
  final la = a.computeLuminance();
  final lb = b.computeLuminance();
  return (la > lb ? la + 0.05 : lb + 0.05) / (la > lb ? lb + 0.05 : la + 0.05);
}

void main() {
  gridTests();

  test('текст на любом цвете шкалы контрастен заливке (>= 4,5:1)', () {
    for (final hex in _scaleColors) {
      final fill = parseHexColor(hex)!;
      expect(
        _contrast(fill, readableOnFill(fill)),
        greaterThanOrEqualTo(4.5),
        reason: hex,
      );
    }
  });

  testWidgets('ячейка в узкой колонке и сдвоенный тур — без переполнения', (
    tester,
  ) async {
    // 48 dp — с запасом уже колонки тура на 360 dp (~80 при трёх турах
    // полосы): ячейка не должна ломаться и при более узкой сетке.
    final club = Team.fromJson(fixtures.team(2, 'Мухаметханов-Ибрагимовский'));
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          fixtureDifficultyProvider.overrideWithValue({
            4: FixtureDifficultyLevel.fromJson(
              fixtures.difficultyLevel(
                level: 4,
                name: 'Қиын',
                color: '#F03E3E',
              ),
            ),
          }),
        ],
        child: MaterialApp(
          localizationsDelegates: AppL10n.localizationsDelegates,
          supportedLocales: AppL10n.supportedLocales,
          builder: (context, app) => MediaQuery(
            data: MediaQuery.of(context).copyWith(
              textScaler: const TextScaler.linear(2),
            ),
            child: app!,
          ),
          home: Scaffold(
            body: SizedBox(
              width: 48,
              child: FixtureCell(
                opponents: [
                  Opponent(club: club, isAway: true, difficulty: 4),
                  Opponent(club: club, isAway: false, difficulty: 4),
                ],
              ),
            ),
          ),
        ),
      ),
    );

    expect(tester.takeException(), isNull);
    expect(find.byType(DecoratedBox), findsWidgets);
  });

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

    // «Қайрат» дома с «Астаной» в туре 1: сложность хозяина — 4. Ячейка
    // залита цветом уровня 4, числа внутри нет.
    final kairatOpponent = find.ancestor(
      of: find.text('Астана (Ү)'),
      matching: find.byType(FixtureCell),
    );
    expect(kairatOpponent, findsOneWidget);
    expect(_fill(tester, kairatOpponent), parseHexColor('#F03E3E'));
    expect(
      find.descendant(of: kairatOpponent, matching: find.text('4')),
      findsNothing,
    );

    // «Ордабасы» в туре 1 не играет — прочерк, а не пустая клетка.
    expect(find.text('—'), findsWidgets);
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

void _wide(WidgetTester tester, {double scale = 1}) {
  tester.view.physicalSize = const Size(360, 800);
  tester.view.devicePixelRatio = 1;
  tester.platformDispatcher.textScaleFactorTestValue = scale;
  addTearDown(tester.view.reset);
  addTearDown(tester.platformDispatcher.clearAllTestValues);
}

void gridTests() {
  for (final scale in [1.0, 2.0]) {
    testWidgets('360 dp, кегль x$scale: три тура без переполнения', (
      tester,
    ) async {
      _wide(tester, scale: scale);
      await _open(tester, _backend());

      expect(tester.takeException(), isNull);
      expect(find.byType(FixtureCell), findsWidgets);
    });
  }

  testWidgets('ячейка тура: Semantics называет соперника и уровень', (
    tester,
  ) async {
    final handle = tester.ensureSemantics();
    await _open(tester, _backend());

    expect(
      find.bySemanticsLabel(RegExp('Астана.*Қиын')),
      findsWidgets,
    );
    handle.dispose();
  });

  testWidgets('туры слева сразу за клубом, фиксированной ширины', (
    tester,
  ) async {
    _wide(tester);
    await _open(tester, _backend(series: _shortSeries()));

    final cell = tester.getRect(find.byType(FixtureCell).first);
    final club = tester.getRect(find.text('Қайрат'));
    // Ячейка одного тура не растянута до правого края, а стоит за клубом.
    expect(cell.right, lessThan(250));
    expect(cell.left - club.right, lessThan(24));
    expect(
      tester
          .getSize(
            find
                .ancestor(
                  of: find.byType(FixtureCell).first,
                  matching: find.byType(SizedBox),
                )
                .first,
          )
          .width,
      AppSizes.fixtureRoundColumn,
    );
  });

  testWidgets('все названия клубов видны целиком на 390 dp', (tester) async {
    tester.view.physicalSize = const Size(390, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    const names = [
      'Кызылжар',
      'Мухаметханов-Ибрагимовский',
      'Қайрат',
      'Астана',
    ];
    final backend = FakeBackend({
      _seriesPath: _series(),
      _teamsPath: [
        for (var i = 0; i < names.length; i++) fixtures.team(i + 1, names[i]),
      ],
      _configPath: fixtures.config(
        difficulty: [
          fixtures.difficultyLevel(level: 1, name: 'A', color: '#69DB7C'),
        ],
      ),
    });
    await _open(tester, backend);

    expect(tester.takeException(), isNull);
    // Самое длинное имя в списке (3 тура × 68 оставляют ему ~160 dp) режется,
    // но «Кызылжар» и прочие обычные имена — целиком.
    for (final name in ['Кызылжар', 'Қайрат', 'Астана']) {
      final paragraph = tester.renderObject<RenderParagraph>(find.text(name));
      expect(paragraph.didExceedMaxLines, isFalse, reason: name);
    }
  });

  testWidgets('легенда одной строкой: «Легко», сегменты уровней, «Сложно»', (
    tester,
  ) async {
    await _open(tester, _backend(), language: 'ru');

    expect(find.text('Легко'), findsOneWidget);
    expect(find.text('Сложно'), findsOneWidget);
    // Имена уровней из /config/ — не текстом, а в Semantics сегментов.
    expect(find.text('Жеңіл'), findsNothing);
  });

  testWidgets('сегменты легенды называют уровни вслух', (tester) async {
    final handle = tester.ensureSemantics();
    await _open(tester, _backend());

    expect(find.bySemanticsLabel('Өте қиын'), findsOneWidget);
    handle.dispose();
  });

  testWidgets('ⓘ в AppBar открывает лист с пояснением FDR', (tester) async {
    await _open(tester, _backend(), language: 'ru');

    expect(find.text('Что такое FDR?'), findsNothing);
    await tester.tap(find.byIcon(Icons.info_outline));
    await tester.pumpAndSettle();

    expect(find.text('Что такое FDR?'), findsOneWidget);
    expect(find.textContaining('Цвет ячейки'), findsOneWidget);
  });

  testWidgets('лист пояснения на 360 dp при кегле x2 прокручивается', (
    tester,
  ) async {
    // pro-review правок 6b: без `isScrollControlled` лист ограничен 9/16
    // экрана, и казахский текст при крупном шрифте в него не помещался.
    _wide(tester, scale: 2);
    await _open(tester, _backend());

    await tester.tap(find.byIcon(Icons.info_outline));
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('FDR деген не?'), findsOneWidget);
  });
}
