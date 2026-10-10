import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/features/fantasy/widgets/price_filter_chips.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fantasy_nav.dart';
import '../../support/fixtures.dart' as fixtures;

/// Прайс-лист своим экраном (неделя 12b, этап 2): справочная витрина всех
/// амплуа без ограничения по линии состава — в отличие от листа выбора
/// игрока (§8). Строка и её разворот — общий виджет `PriceListRow`, его
/// поведение проверяет `player_pick_test.dart`, здесь не повторяется. Здесь —
/// то, чего у листа выбора нет: полный список без ограничения по амплуа,
/// клиентский поиск по имени, лист фильтров с позицией, колонка ближайших
/// туров (переиспользует Этап 1) и оба входа в экран.
const _pricesPath = '/api/v1/fantasy/players/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _teamsPath = '/api/v1/teams/';
const _configPath = '/api/v1/config/';
const _myTeamPath = '/api/v1/fantasy/my-team/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

/// Строка прайс-листа: игрок [id] на линии [position] из клуба [club].
Map<String, Object?> _price(
  int id, {
  required String position,
  required int club,
}) => {
  'id': id,
  'player': {
    'id': id,
    'name': 'Ойыншы Нөмір$id',
    'first_name': 'Ойыншы',
    'last_name': 'Нөмір$id',
    'photo_url_avatar': '',
    'position': position,
    'name_kk': '',
    'name_en': '',
  },
  'club': {
    'id': club,
    'name': 'Клуб $club',
    'name_ru': 'Клуб $club',
    'logo_url': '',
    'kit_primary_color': '#5A6068',
    'kit_secondary_color': '#FFFFFF',
    'kit_image_url': '',
  },
  'price': '5.0',
  'position': position,
  ...fixtures.emptyPriceShowcase,
};

/// По одному игроку каждой линии — прайс-лист листа выбора такого набора не
/// показал бы никогда: он всегда сужен одним амплуа (§8).
List<Map<String, Object?>> _prices() => [
  _price(1, position: 'GK', club: 1),
  _price(2, position: 'DEF', club: 1),
  _price(3, position: 'MID', club: 2),
  _price(4, position: 'FWD', club: 2),
];

FakeBackend _backend({
  List<Map<String, Object?>>? prices,
  Map<String, Object?>? series,
  List<Map<String, Object?>>? teams,
}) => FakeBackend({
  _pricesPath: prices ?? _prices(),
  _seriesPath: series ?? fixtures.fantasySeries(),
  _teamsPath: teams ?? <Map<String, Object?>>[],
  _myTeamPath: {
    'id': 7,
    'name': 'Менің командам',
    'series': 1,
    'budget_left': '100.0',
    'chips_used': <String, int>{},
    'emblem_symbol': 'shield',
    'emblem_color': 'gold',
    'round': fixtures.fantasyRound(),
    'squad': null,
    'free_transfers': 1,
    'transfer_baseline': <int>[],
    'chip': null,
  },
});

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  CacheDatabase? database,
}) async {
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(tester, backend: backend, tokens: _tokens, database: database);
  // Адресом, а не тапами: вход с дома и с трансферов проверяется своими
  // тестами, для остальных путь к экрану — предусловие, а не предмет.
  GoRouter.of(
    tester.element(find.byType(Scaffold).first),
  ).go(AppRoutes.fantasyPriceList);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'показывает игроков всех линий разом, в отличие от листа выбора',
    (tester) async {
      await _open(tester, _backend());

      expect(find.text('Ойыншы Нөмір1'), findsOneWidget);
      expect(find.text('Ойыншы Нөмір2'), findsOneWidget);
      expect(find.text('Ойыншы Нөмір3'), findsOneWidget);
      expect(find.text('Ойыншы Нөмір4'), findsOneWidget);
    },
  );

  testWidgets('поиск по имени сужает список без нового запроса', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);
    expect(backend.requestsTo(_pricesPath), 1);

    await tester.enterText(find.byType(TextField), 'Нөмір3');
    await tester.pumpAndSettle();

    expect(find.text('Ойыншы Нөмір3'), findsOneWidget);
    expect(find.text('Ойыншы Нөмір1'), findsNothing);
    // Поиск клиентский (kickoff этапа 2 — контракт параметра не даёт): ни
    // одного нового запроса к прайс-листу поиск не отправил.
    expect(backend.requestsTo(_pricesPath), 1);
  });

  testWidgets('никого не найдено — сказано словами, а не пустым списком', (
    tester,
  ) async {
    await _open(tester, _backend());

    await tester.enterText(find.byType(TextField), 'жоқ-аты-жоқ');
    await tester.pumpAndSettle();

    expect(find.text('Бұл сүзгі бойынша ойыншы жоқ'), findsOneWidget);
  });

  testWidgets('лист фильтров меняет позицию — список перезапрашивается', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);
    expect(backend.requestsTo(_pricesPath), 1);

    await tester.tap(find.text('Сүзгілер'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қорғаушы'));
    await tester.pumpAndSettle();

    // Тот же контракт `PriceFilter`, что и у листа выбора игрока (§11): смена
    // позиции — новый запрос на бэкенд, а не сужение на клиенте.
    expect(backend.requestsTo(_pricesPath), 2);
  });

  testWidgets('строка клуба в листе фильтров показывает новый выбор сразу', (
    tester,
  ) async {
    // pro-review этапа 6b: лист фильтров строится один раз при открытии, и
    // без своего состояния строка клуба после выбора показывала бы прежнее
    // значение, хотя список за листом уже перезапрошен.
    final backend = _backend(
      teams: [fixtures.team(1, 'Клуб 1'), fixtures.team(2, 'Клуб 2')],
    );
    await _open(tester, backend);

    await tester.tap(find.text('Сүзгілер'));
    await tester.pumpAndSettle();
    expect(find.text('Барлық клубтар'), findsOneWidget);

    await tester.tap(find.text('Барлық клубтар'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Клуб 2').last);
    await tester.pumpAndSettle();

    // Лист фильтров открыт, строка клуба — уже с выбранным клубом.
    expect(find.text('Сүзгілер'), findsWidgets);
    expect(find.text('Барлық клубтар'), findsNothing);
    expect(
      find.descendant(
        of: find.byType(ClubFilterRow),
        matching: find.text('Клуб 2'),
      ),
      findsOneWidget,
    );
    expect(backend.requestsTo(_pricesPath), 2);
  });

  testWidgets('«Тазалау» сбрасывает позицию/клуб/цену, но не сортировку', (
    tester,
  ) async {
    // pro-review этапа 2: сортировка — отдельный контрол вне листа фильтров
    // (чип рядом), и «Тазалау» не должен её трогать — иначе выбор, который
    // человек не открывал, слетает молча.
    await _open(tester, _backend());

    await tester.tap(find.text('Алдымен қымбаттары'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Тегі бойынша').last);
    await tester.pumpAndSettle();
    expect(find.text('Тегі бойынша'), findsOneWidget);

    await tester.tap(find.text('Сүзгілер'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қорғаушы'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Тазалау'));
    await tester.pumpAndSettle();

    expect(find.text('Тегі бойынша'), findsOneWidget);
    expect(find.text('Алдымен қымбаттары'), findsNothing);
  });

  testWidgets(
    'ближайшие туры клуба показаны цветом FDR — переиспользует этап 1',
    (tester) async {
      final series = fixtures.fantasySeries(
        currentRound: fixtures.fantasyRound(id: 1, round: 1),
        rounds: [
          fixtures.fantasyRound(id: 1, round: 1),
          fixtures.fantasyRound(
            id: 2,
            round: 2,
            fixtures: [
              // Клуб 1 — в гостях у клуба 2, тяжёлый матч (5).
              fixtures.roundFixture(
                id: 1,
                home: 2,
                away: 1,
                homeDifficulty: 1,
                awayDifficulty: 5,
              ),
            ],
          ),
        ],
      );
      final backend = FakeBackend({
        _pricesPath: _prices(),
        _seriesPath: series,
        _teamsPath: [
          fixtures.team(1, 'Қайрат'),
          fixtures.team(2, 'Астана'),
        ],
        _configPath: fixtures.config(
          difficulty: [
            fixtures.difficultyLevel(
              level: 5,
              name: 'Өте қиын',
              color: '#80072D',
            ),
          ],
        ),
      });

      await _open(tester, backend);

      // Строка игрока клуба 1 несёт ближайший тур (2-тур) с соперником,
      // покрашенным той же шкалой, что и сетка FDR этапа 1.
      expect(find.text('2-тур'), findsWidgets);
      expect(find.byType(OpponentLabel), findsWidgets);
    },
  );

  testWidgets(
    'сети нет, но прайс-лист был закеширован — список из кеша с плашкой',
    (tester) async {
      final backend = _backend();
      final database = CacheDatabase(NativeDatabase.memory());
      addTearDown(database.close);

      await _open(tester, backend, database: database);
      expect(find.byType(DataAgeBanner), findsNothing);

      await tester.pumpWidget(const SizedBox.shrink());
      backend.offline = true;
      await _open(tester, backend, database: database);

      expect(find.byType(DataAgeBanner), findsOneWidget);
      expect(find.text('Ойыншы Нөмір1'), findsOneWidget);
    },
  );

  testWidgets('вход в прайс-лист стоит на доме фэнтези', (tester) async {
    final backend = _backend();
    await pumpApp(tester, backend: backend, tokens: _tokens);
    tester.view.physicalSize = const Size(900, 3600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpAndSettle();

    await openFantasyTab(tester);
    await tester.scrollUntilVisible(find.text('Бағалар тізімі'), 200);
    await tester.tap(find.text('Бағалар тізімі'));
    await tester.pumpAndSettle();

    expect(find.text('Ойыншы Нөмір1'), findsOneWidget);
  });

  testWidgets('второй вход в прайс-лист стоит на экране трансферов', (
    tester,
  ) async {
    final backend = _backend();
    await pumpApp(tester, backend: backend, tokens: _tokens);
    GoRouter.of(
      tester.element(find.byType(Scaffold).first),
    ).go(AppRoutes.fantasyTransfers);
    await tester.pumpAndSettle();

    await tester.tap(find.byTooltip('Бағалар тізімі'));
    await tester.pumpAndSettle();

    expect(find.text('Ойыншы Нөмір1'), findsOneWidget);
  });
}
