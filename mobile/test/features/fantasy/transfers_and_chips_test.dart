import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';
import '../../support/picker.dart';

const _myTeamPath = '/api/v1/fantasy/my-team/';
const _pricesPath = '/api/v1/fantasy/players/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _teamsPath = '/api/v1/teams/';
const _chipPath = '/api/v1/fantasy/my-team/chip/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

final _now = DateTime.utc(2026, 9, 1, 12);

/// Состав §4.1: вратари 1–2, защитники 3–7, полузащитники 8–12, нападающие
/// 13–15. Запасные прайс-листа — 16–21, по одному-два на линию.
String _position(int id) => switch (id) {
  1 || 2 || 16 => 'GK',
  <= 7 || 17 || 18 => 'DEF',
  <= 12 || 19 || 20 => 'MID',
  _ => 'FWD',
};

const _starters = [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14];
const _bench = [2, 7, 12, 15];

Map<String, Object?> _row(int id, {required bool starter, int? benchOrder}) => {
  'player': {
    'id': id,
    'name': 'Игрок Номер$id',
    'first_name': 'Игрок',
    'last_name': 'Номер$id',
    'photo_url_avatar': '',
    'position': _position(id),
    'name_kk': '',
    'name_en': '',
  },
  'is_starter': starter,
  'bench_order': benchOrder,
  'is_captain': starter && id == 8,
  'is_vice_captain': starter && id == 13,
};

Map<String, Object?> _price(int id) => {
  'id': id,
  'player': {
    'id': id,
    'name': 'Игрок Номер$id',
    'first_name': 'Игрок',
    'last_name': 'Номер$id',
    'photo_url_avatar': '',
    'position': _position(id),
    'name_kk': '',
    'name_en': '',
  },
  'club': {
    'id': id,
    'name': 'Клуб $id',
    'name_ru': 'Клуб $id',
    'logo_url': '',
    'kit_primary_color': '#5A6068',
    'kit_secondary_color': '#FFFFFF',
    'kit_image_url': '',
  },
  'price': '5.0',
  'position': _position(id),
  ...emptyPriceShowcase,
};

/// Команда с собранным составом; [chip] — фишка открытого тура.
Map<String, Object?> _myTeam({
  String? chip,
  Map<String, int> chipsUsed = const {},
}) => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '25.0',
  'chips_used': chipsUsed,
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': {
    'id': 78,
    'round': 25,
    'deadline_at': _now.add(const Duration(days: 3)).toIso8601String(),
    'status': 'upcoming',
    'fixtures': const <Map<String, Object?>>[],
  },
  'squad': {
    'rows': [
      for (final id in _starters) _row(id, starter: true),
      for (final (index, id) in _bench.indexed)
        _row(id, starter: false, benchOrder: index + 1),
    ],
    'is_inherited': false,
  },
  'free_transfers': 1,
  // Базовый набор — тот же состав: правок в этом туре ещё не делали.
  'transfer_baseline': [..._starters, ..._bench],
  'chip': chip,
};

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
      'fixtures': const <Map<String, Object?>>[],
    },
  ],
};

FakeBackend _backend({
  String? chip,
  Map<String, int> chipsUsed = const {},
  bool wildcard = false,
}) => FakeBackend({
  _myTeamPath: _myTeam(chip: chip, chipsUsed: chipsUsed),
  _pricesPath: [for (var id = 1; id <= 21; id++) _price(id)],
  _seriesPath: _series(wildcard: wildcard),
  _teamsPath: <Map<String, Object?>>[],
  _chipPath: _myTeam(chip: 'triple_captain'),
});

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  FakeAnalytics? analytics,
}) async {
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

/// Меняет игрока [outgoing] на [incoming] через панель выбранного.
Future<void> _replace(
  WidgetTester tester,
  int outgoing,
  int incoming,
) async {
  await tester.tap(find.text('Номер$outgoing'));
  await tester.pumpAndSettle();
  await tester.tap(find.text('Ауыстыру'));
  await tester.pumpAndSettle();
  await scrollPickerTo(tester, find.text('Игрок Номер$incoming'));
  await tester.tap(find.text('Игрок Номер$incoming'));
  await tester.pumpAndSettle();
}

Future<void> _openChips(WidgetTester tester) async {
  await tester.tap(find.byTooltip('Фишкалар'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'первый трансфер бесплатен, второй показывает цену до сохранения',
    (
      tester,
    ) async {
      final backend = _backend();
      await _open(tester, backend);

      await _replace(tester, 3, 17);

      expect(find.text('Номер17'), findsOneWidget);
      expect(find.text('Номер3'), findsNothing);
      // Бесплатных было одно — трансфер его потратил, но очков не стоил.
      expect(find.text('1 трансфер'), findsOneWidget);
      expect(find.text('0'), findsWidgets);

      await _replace(tester, 4, 18);

      // Критерий приёмки: цену в очках человек видит ДО подтверждения.
      expect(find.text('2 трансфер · −4 ұпай'), findsOneWidget);
      // Состав на сервер при этом не уходил — платит он только за сохранённое.
      expect(backend.requestsTo('/api/v1/fantasy/my-team/squad/'), 0);
    },
  );

  testWidgets('Wildcard в туре обнуляет цену трансферов', (tester) async {
    await _open(tester, _backend(chip: 'wildcard', wildcard: true));

    await _replace(tester, 3, 17);
    await _replace(tester, 4, 18);

    expect(find.text('2 трансфер'), findsOneWidget);
    expect(find.textContaining('ұпай'), findsNothing);
  });

  testWidgets('замена не выпускает за бюджет и лимит клуба', (tester) async {
    await _open(tester, _backend());

    await tester.tap(find.text('Номер3'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Ауыстыру'));
    await tester.pumpAndSettle();

    // Уже собранные недоступны: замена — это обмен на того, кого в составе нет.
    expect(find.text('Құрамда бар'), findsWidgets);
    // Полузащитник вместо защитника ломает схему §4.1 — место принадлежит
    // линии, и такую замену экран не предлагает. Отказ ищется с прокруткой:
    // игроки чужой линии лежат ниже своей, а строка прайс-листа с недели 8
    // вдвое выше — разом весь список не монтируется.
    await scrollPickerTo(tester, find.text('Бұл амплуада бос орын жоқ'));

    expect(find.text('Бұл амплуада бос орын жоқ'), findsWidgets);
  });

  testWidgets('фишка включается и показывается включённой', (tester) async {
    final backend = _backend();
    final analytics = FakeAnalytics();
    await _open(tester, backend, analytics: analytics);

    await _openChips(tester);
    expect(find.text('Үштік капитан'), findsOneWidget);
    // Wildcard короткой серии не показывается вовсе (§4.1).
    expect(find.text('Wildcard'), findsNothing);

    await tester.tap(find.widgetWithText(FilledButton, 'Қосу').first);
    await tester.pumpAndSettle();

    final request = backend.requests.lastWhere(
      (request) => request.path == _chipPath,
    );
    expect(
      jsonDecode(jsonEncode(request.data)),
      {'chip': 'triple_captain'},
    );
    expect(find.text('Фишка қосылды'), findsOneWidget);
    expect(find.text('Осы турда қосулы'), findsOneWidget);
    expect(find.text('Алып тастау'), findsOneWidget);
    // §9: фишка названа кодом контракта, а не именем в Dart, — в отчёте она
    // должна совпадать с тем, чем её знает бэкенд.
    expect(
      analytics.parametersOf('chip_used'),
      {'chip': 'triple_captain', 'round': 25},
    );
  });

  testWidgets('снятая до дедлайна фишка возвращает тур себе', (tester) async {
    // §4.1 даёт снять фишку, пока тур открыт: один ошибочный тап иначе
    // отбирал бы одну из трёх на всю серию.
    final backend = _backend()
      ..sequences[_chipPath] = [
        _myTeam(
          chip: 'triple_captain',
          chipsUsed: const {'triple_captain': 78},
        ),
        _myTeam(),
      ];
    await _open(tester, backend);
    await _openChips(tester);

    await tester.tap(find.widgetWithText(FilledButton, 'Қосу').first);
    await tester.pumpAndSettle();
    // Подтверждение включения досматривается до конца: снек-бары встают в
    // очередь, и второй появился бы только после того, как уйдёт первый.
    await tester.pump(const Duration(seconds: 5));

    await tester.tap(find.text('Алып тастау'));
    await tester.pumpAndSettle();

    expect(find.text('Фишка алынды'), findsOneWidget);
    // Тур свободен, фишка снова доступна: ни «включена», ни «уже сыграна».
    expect(find.text('Осы турда қосулы'), findsNothing);
    expect(find.text('Бұл фишка серияда бұрын ойналған'), findsNothing);
    expect(find.widgetWithText(FilledButton, 'Қосу'), findsWidgets);
    expect(backend.requestsTo(_chipPath), 2);
  });

  testWidgets('сыгранная в серии фишка недоступна с объяснением', (
    tester,
  ) async {
    await _open(tester, _backend(chipsUsed: const {'bench_boost': 70}));

    await _openChips(tester);

    expect(find.text('Бұл фишка серияда бұрын ойналған'), findsOneWidget);
    final played = tester.widget<FilledButton>(
      find.descendant(
        of: find.widgetWithText(ListTile, 'Орындықты іске қосу'),
        matching: find.byType(FilledButton),
      ),
    );
    expect(played.onPressed, isNull);
  });

  testWidgets('Wildcard показывается только в длинной серии', (tester) async {
    await _open(tester, _backend(wildcard: true));

    await _openChips(tester);

    expect(find.text('Wildcard'), findsOneWidget);
    expect(find.text('Осы турда трансферлер тегін.'), findsOneWidget);
  });
}
