import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/features/fantasy/widgets/assembly_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

const _myTeamPath = '/api/v1/fantasy/my-team/';
const _squadPath = '/api/v1/fantasy/my-team/squad/';
const _pricesPath = '/api/v1/fantasy/players/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _teamsPath = '/api/v1/teams/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

final _now = DateTime.utc(2026, 9, 1, 12);

/// Строка прайс-листа: игрок [id] на линии [position] из клуба [club].
Map<String, Object?> _price(
  int id, {
  required String position,
  required int club,
  String price = '5.0',
}) => {
  'id': id,
  'player': {
    'id': id,
    'name': 'Игрок Номер$id',
    'first_name': 'Игрок',
    'last_name': 'Номер$id',
    'position': position,
    'name_kk': '',
    'name_en': '',
  },
  'club': {
    'id': club,
    'name': 'Клуб $club',
    'name_ru': 'Клуб $club',
    'logo_url': '',
  },
  'price': price,
  'position': position,
  ...emptyPriceShowcase,
};

/// Прайс-лист серии с запасом на каждой линии.
///
/// Три защитника клуба 7 — чтобы четвёртый его игрок упёрся в лимит §4.1, а
/// последний нападающий стоит почти весь бюджет: на него не должно хватить.
List<Map<String, Object?>> _prices() => [
  for (var id = 1; id <= 3; id++) _price(id, position: 'GK', club: id),
  for (var id = 4; id <= 6; id++) _price(id, position: 'DEF', club: 7),
  for (var id = 7; id <= 10; id++) _price(id, position: 'DEF', club: id),
  for (var id = 11; id <= 16; id++) _price(id, position: 'MID', club: id),
  for (var id = 17; id <= 19; id++) _price(id, position: 'FWD', club: id),
  _price(20, position: 'FWD', club: 20, price: '96.0'),
];

Map<String, Object?> _series({bool wildcard = false}) => {
  'id': 1,
  'name': 'Күзгі сериясы',
  'name_ru': 'Осенняя серия',
  'season': 2026,
  'start_round': 23,
  'end_round': 30,
  'budget': '100.0',
  'wildcard_available': wildcard,
  'injuries_supported': false,
  'current_round': null,
  // Туры серии: их список нужен ленте выбора тура на экране очков (§4.3).
  // Здесь один — экран очков эти тесты не открывают, а разбор ответа
  // требует поля.
  'rounds': [
    {
      'id': 78,
      'round': 25,
      'deadline_at': '2026-09-04T12:00:00.000Z',
      'status': 'upcoming',
    },
  ],
};

/// Команда без состава: с неё начинают все (§10 DoD).
Map<String, Object?> _myTeam() => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '100.0',
  'chips_used': <String, int>{},
  'round': {
    'id': 78,
    'round': 25,
    'deadline_at': _now.add(const Duration(days: 3)).toIso8601String(),
    'status': 'upcoming',
  },
  'squad': null,
  'free_transfers': 1,
  'transfer_baseline': <int>[],
  'chip': null,
};

FakeBackend _backend() => FakeBackend({
  _myTeamPath: _myTeam(),
  _pricesPath: _prices(),
  _seriesPath: _series(),
  _teamsPath: <Map<String, Object?>>[],
  _squadPath: {
    'transfers': {'transfers': 0, 'cost': 0, 'free_left': 1},
    'budget_left': '25.0',
  },
});

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  FakeAnalytics? analytics,
}) async {
  // Холст выше телефонного: и поле, и лист выбора — списки, а они монтируют
  // только видимое. Проверяется здесь сбор состава, а не вёрстка на узком
  // экране, — её смотрит рантайм-прогон.
  tester.view.physicalSize = const Size(900, 2200);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend,
    tokens: _tokens,
    now: () => _now,
    analytics: analytics,
  );
  await tester.tap(find.text('Фэнтези').last);
  await tester.pumpAndSettle();
}

/// Открывает прайс-лист с [slot]-го свободного места поля.
Future<void> _openSlot(WidgetTester tester, int slot) async {
  await tester.tap(find.text('Бос орын').at(slot));
  await tester.pumpAndSettle();
}

/// Берёт игрока [id] из открытого прайс-листа.
Future<void> _pick(WidgetTester tester, int id) async {
  await tester.tap(find.text('Игрок Номер$id'));
  await tester.pumpAndSettle();
}

/// Собирает пятнадцать: два вратаря, пять защитников, пять полузащитников и
/// три нападающих — состав §4.1.
Future<void> _assembleFifteen(WidgetTester tester) async {
  const squad = [1, 2, 7, 8, 9, 10, 4, 11, 12, 13, 14, 15, 17, 18, 19];
  for (final id in squad) {
    await _openSlot(tester, 0);
    await _pick(tester, id);
  }
}

/// Параметры последнего запроса прайс-листа.
Map<String, dynamic> _lastPriceQuery(FakeBackend backend) => backend.requests
    .lastWhere((request) => request.path == _pricesPath)
    .queryParameters;

void main() {
  testWidgets('пустое место на поле открывает прайс-лист своей линии', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);

    await _openSlot(tester, 0);

    // Амплуа задаёт место, а не пользователь: фильтр уехал на бэкенд, своей
    // фильтрации у клиента нет (критерий приёмки этапа).
    expect(_lastPriceQuery(backend)['position'], 'GK');
    expect(find.text('Қақпашы'), findsWidgets);
    expect(find.text('Игрок Номер1'), findsOneWidget);
  });

  testWidgets('выбранный игрок встаёт на поле, а бюджет уменьшается', (
    tester,
  ) async {
    await _open(tester, _backend());

    await _openSlot(tester, 0);
    await _pick(tester, 1);

    expect(find.text('Номер1'), findsOneWidget);
    expect(find.text('1/15'), findsOneWidget);
    // Сто минус пять: бюджет считается на клиенте по прайс-листу и меняется в
    // тот же кадр, а не после сохранения (§8).
    expect(find.text('95,0'), findsOneWidget);
  });

  testWidgets('недоступные по цене и по лимиту клуба видны недоступными', (
    tester,
  ) async {
    await _open(tester, _backend());

    // Три защитника клуба 7 — четвёртый его игрок упирается в лимит §4.1.
    for (final id in [4, 5, 6]) {
      await _openSlot(tester, 2);
      await _pick(tester, id);
    }
    await _openSlot(tester, 2);

    expect(
      find.text('Құрамда бір клубтан үш ойыншыдан артық болмайды'),
      findsOneWidget,
    );
    // Недоступный не исчезает из списка: по его цене человек понимает, кого
    // надо продать.
    expect(find.text('Игрок Номер7'), findsOneWidget);
  });

  testWidgets('на кого не хватает бюджета — тот в списке, но недоступен', (
    tester,
  ) async {
    await _open(tester, _backend());

    await _openSlot(tester, 0);
    await _pick(tester, 1);
    // Нападающий за 96,0 при остатке 95,0.
    await _openSlot(tester, 11);

    expect(find.text('Игрок Номер20'), findsOneWidget);
    expect(find.text('Бюджет жетпейді'), findsOneWidget);

    await tester.tap(find.text('Игрок Номер20'));
    await tester.pumpAndSettle();

    // Тап по недоступному не берёт его и не закрывает лист.
    expect(find.text('Игрок Номер20'), findsOneWidget);
  });

  testWidgets('порядок и клуб уезжают на бэкенд, а не считаются на клиенте', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);
    await _openSlot(tester, 0);

    await tester.tap(find.text('Алдымен қымбаттары'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Тегі бойынша').last);
    await tester.pumpAndSettle();

    expect(_lastPriceQuery(backend)['sort'], 'name');
    expect(_lastPriceQuery(backend)['position'], 'GK');
  });

  testWidgets('пятнадцатый выбранный превращает сбор в правку состава', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);

    await _assembleFifteen(tester);

    // Поле сменилось: у собранного состава есть старт и скамейка, у
    // собираемого их не было.
    expect(find.byType(AssemblyField), findsNothing);
    expect(find.byType(SquadField), findsOneWidget);
    expect(find.text('Негізгі құрам'), findsOneWidget);
    expect(find.text('15/15'), findsOneWidget);
    // Сохранить пока нельзя: повязки назначает человек, схема по умолчанию их
    // не раздаёт.
    expect(find.text('Капитан етіңіз'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Сақтау'), findsOneWidget);
    expect(backend.requestsTo(_squadPath), 0);
  });

  testWidgets('собранный состав уходит на сервер после назначения повязок', (
    tester,
  ) async {
    final backend = _backend();
    final analytics = FakeAnalytics();
    await _open(tester, backend, analytics: analytics);
    await _assembleFifteen(tester);

    for (final (id, action) in [
      (11, 'Капитан ету'),
      (12, 'Вице-капитан ету'),
    ]) {
      await tester.tap(find.text('Номер$id'));
      await tester.pumpAndSettle();
      await tester.tap(find.text(action));
      await tester.pumpAndSettle();
    }
    await tester.tap(find.widgetWithText(FilledButton, 'Сақтау'));
    await tester.pumpAndSettle();

    expect(backend.requestsTo(_squadPath), 1);
    expect(find.text('Құрам сақталды'), findsOneWidget);
    // §9: сохранение состава — вторая половина ступени «собран состав».
    // `is_first` отличает первую сборку от последующих правок: провал воронки
    // §9 живёт именно между заведением команды и этим событием.
    expect(
      analytics.parametersOf('squad_saved'),
      {'round': 25, 'is_first': 'true'},
    );
    // Назначение капитана — отдельное событие и уходит по жесту, а не при
    // сохранении: вице-капитан событием не считается, §9 его не называет.
    expect(analytics.countOf('captain_changed'), 1);
    // Трансферов при первой сборке нет — сравнивать было не с чем.
    expect(analytics.countOf('transfer_made'), 0);
  });
}
