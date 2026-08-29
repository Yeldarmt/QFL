import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

const _configPath = '/api/v1/config/';
const _roundsPath = '/api/v1/matches/rounds/';
const _standingsPath = '/api/v1/standings/';
const _teamsPath = '/api/v1/teams/';
const _teamPath = '/api/v1/teams/4/';
const _squadPath = '/api/v1/teams/4/squad/';
const _forwardPath = '/api/v1/players/3/';
const _keeperPath = '/api/v1/players/1/';

void main() {
  late FakeBackend backend;
  late CacheDatabase database;

  Future<void> pumpPlayer(WidgetTester tester, String name) async {
    await pumpApp(
      tester,
      language: 'ru',
      backend: backend,
      database: database,
    );
    await tester.tap(find.text('Таблица'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Клубы'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қайрат'));
    await tester.pumpAndSettle();
    await tester.tap(find.text(name));
    await tester.pumpAndSettle();
  }

  setUp(() {
    backend = FakeBackend({
      _configPath: fixtures.config(),
      _roundsPath: <Object?>[],
      _standingsPath: <Object?>[],
      _teamsPath: [fixtures.fullTeam(4, 'Қайрат')],
      _teamPath: fixtures.fullTeam(4, 'Қайрат'),
      _squadPath: [
        fixtures.player(
          id: 1,
          name: 'Темірлан Анарбеков',
          position: 'GK',
          jerseyNumber: 1,
        ),
        fixtures.player(id: 3, name: 'Дастан Сатпаев', position: 'FWD'),
      ],
      _forwardPath: fixtures.player(
        id: 3,
        name: 'Дастан Сатпаев',
        position: 'FWD',
        teamId: 4,
        seasonStats: [fixtures.seasonStats()],
      ),
      _keeperPath: fixtures.player(
        id: 1,
        name: 'Темірлан Анарбеков',
        position: 'GK',
        jerseyNumber: 1,
        teamId: 4,
        seasonStats: [
          fixtures.seasonStats(goals: 0, cleanSheets: 9, goalsConceded: 14),
        ],
      ),
    });
    database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);
  });

  testWidgets('статистика сезона показана в карточке', (tester) async {
    await pumpPlayer(tester, 'Дастан Сатпаев');

    expect(find.text('Статистика сезона'), findsOneWidget);
    expect(find.text('Матчи'), findsOneWidget);
    expect(find.text('20'), findsOneWidget);
    expect(find.text('Голы'), findsOneWidget);
    expect(find.text('7'), findsOneWidget);
  });

  testWidgets('вратарю показаны сухие матчи, а не голы и передачи',
      (tester) async {
    await pumpPlayer(tester, 'Темірлан Анарбеков');

    // Набор показателей зависит от амплуа: «0 голов, 0 передач» у вратаря —
    // это шум, а не информация.
    expect(find.text('Сухие матчи'), findsOneWidget);
    expect(find.text('Пропущенные голы'), findsOneWidget);
    expect(find.text('Голы'), findsNothing);
    expect(find.text('Голевые передачи'), findsNothing);
  });

  testWidgets('без сыгранных матчей показано состояние, а не нули',
      (tester) async {
    backend.responses[_forwardPath] = fixtures.player(
      id: 3,
      name: 'Дастан Сатпаев',
      position: 'FWD',
      teamId: 4,
      seasonStats: const [],
    );
    await pumpPlayer(tester, 'Дастан Сатпаев');

    expect(find.text('Статистики нет'), findsOneWidget);
    expect(find.text('Матчи'), findsNothing);
  });

  testWidgets('гражданство показано так, как его локализовал бэкенд',
      (tester) async {
    backend.responses[_forwardPath] = fixtures.player(
      id: 3,
      name: 'Дастан Сатпаев',
      position: 'FWD',
      teamId: 4,
      countryCode: 'GH',
      // Бэкенд отдаёт название на языке запроса: сырое «Ghana» из источника
      // до клиента не доходит (справочник стран в `catalog/countries.py`).
      countryName: 'Гана',
      isLegionnaire: true,
      seasonStats: [fixtures.seasonStats()],
    );
    await pumpPlayer(tester, 'Дастан Сатпаев');

    expect(find.text('Гана'), findsOneWidget);
    expect(find.text('Легионер'), findsOneWidget);
  });

  testWidgets('казахского имени нет — показана русская форма из name',
      (tester) async {
    // Источник не отдаёт `name_kk` ни у одного игрока, и бэкенд подставляет в
    // `name` русскую форму (решение заказчика 2026-08-29). Клиент показывает
    // то, что пришло, а не пустое поле.
    await pumpPlayer(tester, 'Дастан Сатпаев');

    expect(find.text('Дастан Сатпаев'), findsWidgets);
  });

  testWidgets('без сети карточка открывается из кеша с плашкой времени',
      (tester) async {
    await pumpPlayer(tester, 'Дастан Сатпаев');
    expect(find.byType(DataAgeBanner), findsNothing);

    await tester.pumpWidget(const SizedBox.shrink());
    backend.offline = true;
    await pumpPlayer(tester, 'Дастан Сатпаев');

    expect(find.byType(DataAgeBanner), findsOneWidget);
    expect(find.text('Статистика сезона'), findsOneWidget);
  });
}
