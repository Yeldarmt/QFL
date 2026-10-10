import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/time/live_polling.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/features/fantasy/widgets/round_total_card.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fantasy_nav.dart';
import '../../support/fixtures.dart';

/// Экран очков с расшифровкой по игроку (§4.3, DoD недели 6).
///
/// Проверяются те критерии приёмки, которые про ЭКРАН: видно ли, за что
/// начислено, видно ли удвоение отдельной строкой, видно ли отменённое после
/// VAR, объяснён ли статус тура, показан ли отказ по чужой команде. Сходимость
/// суммы проверяется без кадров (`round_breakdown_test.dart`) и об живой ответ
/// движка (`backend/tests/test_fantasy_points_api.py`).
const _myTeamPath = '/api/v1/fantasy/my-team/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _pricesPath = '/api/v1/fantasy/players/';
const _teamsPath = '/api/v1/teams/';
const _pointsPath = '/api/v1/fantasy/rounds/25/points/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

final _now = DateTime.utc(2026, 9, 15, 12);

Map<String, Object?> _player(int id, String position) => {
  'id': id,
  'name': 'Игрок Номер$id',
  'first_name': 'Игрок',
  'last_name': 'Номер$id',
  'photo_url_avatar': '',
  'position': position,
};

/// Состав §4.1 в порядке: вратари, защитники, полузащитники, нападающие.
String _position(int id) => switch (id) {
  1 || 2 => 'GK',
  <= 7 => 'DEF',
  <= 12 => 'MID',
  _ => 'FWD',
};

Map<String, Object?> _row(int id, {required bool starter, int? benchOrder}) =>
    squadRow(
      id,
      position: _position(id),
      starter: starter,
      benchOrder: benchOrder,
      // Капитан — стартовый: повязка на запасном не удваивает ничего, и
      // строка бонуса в таком туре не появляется по существу.
      captain: id == 11,
      viceCaptain: id == 1,
      firstName: 'Игрок',
      lastName: 'Номер',
    );

Map<String, Object?> _entry(
  int id, {
  required int player,
  required String rule,
  required int points,
  bool voided = false,
}) => {
  'id': id,
  'player': _player(player, _position(player)),
  'match': 1,
  'event': null,
  'rule_code': rule,
  'points': points,
  'is_voided': voided,
};

Map<String, Object?> _series() => fantasySeries(
  rounds: [
    fantasyRound(),
    fantasyRound(
      id: 79,
      round: 26,
      deadlineAt: '2026-09-22T12:00:00.000Z',
      status: 'upcoming',
    ),
  ],
);

Map<String, Object?> _myTeam() => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '2.0',
  'chips_used': <String, int>{},
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': null,
  'squad': null,
  'free_transfers': null,
  'transfer_baseline': null,
  'chip': null,
};

Map<String, Object?> _points({
  String status = 'final',
  String? chip,
  Object? reckoning = _defaultReckoning,
  int? total = 20,
}) => {
  'round': fantasyRound(status: status),
  'team': {
    'id': 7,
    'name': 'Менің командам',
    'emblem_symbol': 'shield',
    'emblem_color': 'gold',
  },
  'squad': {
    'rows': [
      for (var id = 1; id <= 11; id++) _row(id, starter: true),
      for (var id = 12; id <= 15; id++)
        _row(id, starter: false, benchOrder: id - 11),
    ],
    'is_inherited': false,
  },
  'entries': [
    _entry(1, player: 11, rule: 'goal', points: 4),
    _entry(2, player: 11, rule: 'appearance', points: 1),
    // Отменённое после VAR: строка остаётся, в сумму не идёт (§4.3).
    _entry(3, player: 5, rule: 'assist', points: 3, voided: true),
    _entry(4, player: 5, rule: 'yellow_card', points: -1),
    // Кода клиент не знает: строка обязана остаться с очками, иначе сумма
    // перестанет сходиться с итогом.
    _entry(5, player: 2, rule: 'hat_trick_bonus', points: 2),
  ],
  'matches': <Object?>[],
  'chip': chip,
  'points': 20,
  'transfer_cost': 4,
  'adjustment': {'code': 'manual_adjustment', 'points': -2},
  'total': total,
  'rank': 3,
  'reckoning': reckoning,
};

const Map<String, Object?> _defaultReckoning = {
  'counted': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
  'captain': 11,
  'captain_multiplier': 2,
  'substitutions': <Object?>[],
};

FakeBackend _backend({
  String status = 'final',
  String? chip,
  Object? reckoning = _defaultReckoning,
}) => FakeBackend({
  _myTeamPath: _myTeam(),
  _seriesPath: _series(),
  _pricesPath: <Object?>[],
  _teamsPath: <Object?>[],
  _pointsPath: _points(status: status, chip: chip, reckoning: reckoning),
});

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  FakeAnalytics? analytics,
}) async {
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend,
    tokens: _tokens,
    now: () => _now,
    analytics: analytics,
  );
  // Через дом: он корень таба, и расшифровка открывается его кнопкой
  // «Тур қорытындысы» (гейт 1 недели 11).
  await openFantasyTab(tester);
  await tester.tap(find.widgetWithText(OutlinedButton, 'Тур қорытындысы'));
  await tester.pumpAndSettle();
}

/// Расшифровка списком: с этапа 6a экран открывается полем, а начисления
/// поимённо — за переключателем «Тізім».
Future<void> _showList(WidgetTester tester) async {
  await tester.tap(find.text('Тізім'));
  await tester.pumpAndSettle();
}

/// Расклад с автозаменой: защитник 3 не вышел, вместо него — запасной 12.
const Map<String, Object?> _subReckoning = {
  'counted': [1, 2, 4, 5, 6, 7, 8, 9, 10, 11, 12],
  'captain': 11,
  'captain_multiplier': 2,
  'substitutions': [
    {'player_out': 3, 'player_in': 12},
  ],
};

void main() {
  testWidgets('гостю входа в очки нет', (tester) async {
    // Без токенов таб закрыт `AccountGuard` (§4.5): гость видит на доме
    // приглашение войти, а не кнопки, ведущие из требования аккаунта в
    // требование аккаунта на уровень глубже.
    await pumpApp(tester);
    await openFantasyTab(tester);

    expect(find.text('Аккаунт қажет'), findsOneWidget);
    expect(find.byTooltip('Ұпайлар'), findsNothing);
  });

  testWidgets('вошедшему вход в очки есть и с дома, и из шапки состава', (
    tester,
  ) async {
    // Обратная половина проверки выше: гейт закрывает вход по отсутствию
    // сессии, а не вообще. Входов у расшифровки два — кнопка дома и иконка в
    // шапке «Моей команды», — и оба обязаны быть на месте у вошедшего.
    await pumpApp(
      tester,
      backend: _backend(),
      tokens: _tokens,
      now: () => _now,
    );
    await openFantasyTab(tester);
    expect(
      find.widgetWithText(OutlinedButton, 'Тур қорытындысы'),
      findsOneWidget,
    );

    await tester.tap(find.widgetWithText(FilledButton, 'Құрамды таңдау'));
    await tester.pumpAndSettle();
    expect(find.byTooltip('Ұпайлар'), findsOneWidget);
  });

  testWidgets('открытие расшифровки отмечается своей, а не чужой', (
    tester,
  ) async {
    // §4.3 называет расшифровку самой важной технической частью продукта, и
    // §9 просит знать, доходят ли до неё вообще. Тура в параметрах нет
    // намеренно: в момент открытия он ещё не известен — ждать его значило бы
    // считать открытым не экран, а удавшуюся загрузку.
    final analytics = FakeAnalytics();
    await _open(tester, _backend(), analytics: analytics);

    expect(analytics.parametersOf('points_screen_opened'), {'is_own': 'true'});
  });

  testWidgets('у каждого игрока видно, за что именно ему начислено', (
    tester,
  ) async {
    await _open(tester, _backend());
    await _showList(tester);

    // Критерий приёмки: не только сумма, а правило поимённо.
    expect(find.text('Гол'), findsOneWidget);
    expect(find.text('Алаңға шығу'), findsOneWidget);
    expect(find.text('Сары карточка'), findsOneWidget);
    expect(find.text('Игрок Номер11'), findsOneWidget);
    // Скамейка показана своей секцией: её очки не в зачёте, но они есть.
    expect(find.text('Қосалқы құрам'), findsOneWidget);
  });

  testWidgets('множитель капитана — отдельная строка, а не удвоенная сумма', (
    tester,
  ) async {
    await _open(tester, _backend());

    // Критерий приёмки: удвоение видно как самостоятельное слагаемое.
    expect(find.text('Капитан ×2'), findsOneWidget);
    expect(find.text('Трансферлер'), findsOneWidget);
    expect(find.text('Қолмен түзету'), findsOneWidget);
    expect(find.text('Тур қорытындысы'), findsOneWidget);
  });

  testWidgets('отменённое после VAR показано отменённым, а не исчезает', (
    tester,
  ) async {
    await _open(tester, _backend());
    await _showList(tester);

    // Критерий приёмки §4.3: строка остаётся объяснением упавшего числа.
    expect(find.text('Голға дайындама'), findsOneWidget);
    expect(find.text('VAR болдырмады'), findsOneWidget);
  });

  testWidgets('незнакомый код показан общей подписью, а не пропущен', (
    tester,
  ) async {
    await _open(tester, _backend());
    await _showList(tester);

    // Критерий приёмки: пропущенная строка сломала бы сходимость суммы.
    // Такое бывает, когда приложение старее бэкенда.
    expect(find.text('Белгісіз'), findsOneWidget);
  });

  testWidgets('идущий тур объяснён статусом', (tester) async {
    await _open(tester, _backend(status: 'live'));

    // Критерий приёмки: цифры меняются, и человеку сказано почему.
    expect(find.text('Жүріп жатыр'), findsOneWidget);
    expect(
      find.text('Матчтар жүріп жатыр — ұпайлар әлі өзгереді.'),
      findsOneWidget,
    );
  });

  testWidgets('сыгранная фишка названа в итоге тура', (tester) async {
    await _open(tester, _backend(chip: 'bench_boost'));

    expect(find.text('Фишка: Орындықты іске қосу'), findsOneWidget);
  });

  testWidgets('неподведённый тур не показывает нулей вместо очков', (
    tester,
  ) async {
    await _open(tester, _backend(reckoning: null));

    // «Ещё не считали» и «набрал ноль» — разные вещи, и нулём тур, который
    // не пересчитывали, называть нельзя.
    expect(find.text('Ұпайлар әлі есептелген жоқ'), findsOneWidget);
    expect(find.text('Тур қорытындысы'), findsNothing);
  });

  testWidgets('чужая расшифровка до дедлайна показывает причину отказа', (
    tester,
  ) async {
    final backend = _backend();
    backend.statuses[_pointsPath] = [403];
    backend.responses[_pointsPath] = {
      'code': 'squad_hidden',
      'detail': 'Чужой состав откроется после дедлайна.',
    };

    await _open(tester, backend);

    // Критерий приёмки: подпись отказа, а не пустой экран.
    expect(
      find.text('Басқа команданың құрамы тур дедлайнынан кейін ашылады'),
      findsOneWidget,
    );
  });

  group('поле очков (AC-6a.1)', () {
    testWidgets('по умолчанию — поле, у капитана очки с множителем', (
      tester,
    ) async {
      await _open(tester, _backend());

      expect(find.byType(SquadField), findsOneWidget);
      // Капитан 11: гол 4 + выход 1, ×2 — на карточке 10, как в FPL.
      expect(find.text('10'), findsOneWidget);
      // Итог тура — над полем, в той же прокрутке.
      expect(find.byType(RoundTotalCard), findsOneWidget);
    });

    testWidgets('неподведённый тур — прочерки на карточках, а не нули', (
      tester,
    ) async {
      await _open(tester, _backend(reckoning: null));

      expect(find.text('—'), findsNWidgets(15));
      expect(find.text('0'), findsNothing);
      expect(find.text('Ұпайлар әлі есептелген жоқ'), findsOneWidget);
    });

    testWidgets('автозамена помечена стрелками, состав не переставлен', (
      tester,
    ) async {
      await _open(tester, _backend(reckoning: _subReckoning));

      expect(find.byIcon(Icons.arrow_upward), findsOneWidget);
      expect(find.byIcon(Icons.arrow_downward), findsOneWidget);
      // Вышедший с лавки остаётся на скамейке: состав — как заморожен.
      expect(find.bySemanticsLabel(RegExp('Автоауыстырумен шықты')),
          findsOneWidget);
    });

    testWidgets('унаследованный состав — без плашки «останется так»', (
      tester,
    ) async {
      final backend = _backend();
      final points = _points();
      (points['squad']! as Map<String, Object?>)['is_inherited'] = true;
      backend.responses[_pointsPath] = points;
      await _open(tester, backend);

      // Тур сыгран: обещание «если не менять, останется так» здесь ложно.
      expect(find.byIcon(Icons.history), findsNothing);
      expect(find.byType(SquadField), findsOneWidget);
    });

    testWidgets('не попавший в зачёт приглушён и назван скринридеру', (
      tester,
    ) async {
      await _open(tester, _backend());

      // Скамейка без «Скамейки в дело»: четверо запасных не в зачёте.
      expect(
        find.bySemanticsLabel(RegExp('Есепке кірмеді')),
        findsNWidgets(4),
      );
    });
  });

  group('«Менің командам» без открытого тура (AC-6a.2)', () {
    Future<void> openMyTeamWith(
      WidgetTester tester,
      FakeBackend backend,
    ) async {
      tester.view.physicalSize = const Size(900, 3600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await pumpApp(
        tester,
        backend: backend,
        tokens: _tokens,
        now: () => _now,
      );
      await openMyTeam(tester);
    }

    testWidgets('показывает поле замороженного тура с очками', (tester) async {
      await openMyTeamWith(tester, _backend());

      expect(find.text('Ашық тур жоқ'), findsNothing);
      expect(find.text('25-тур'), findsOneWidget);
      expect(find.byType(SquadField), findsOneWidget);
      expect(find.text('10'), findsOneWidget);
    });

    testWidgets('тур ещё не играли — «Ашық тур жоқ», как раньше', (
      tester,
    ) async {
      final backend = _backend();
      backend.responses[_seriesPath] = fantasySeries(
        rounds: [
          fantasyRound(
            deadlineAt: '2026-09-22T12:00:00.000Z',
            status: 'upcoming',
          ),
        ],
      );
      await openMyTeamWith(tester, backend);

      expect(find.text('Ашық тур жоқ'), findsOneWidget);
      expect(find.byType(SquadField), findsNothing);
    });

    testWidgets('серия не загрузилась — отказ с повтором, а не «тура нет»', (
      tester,
    ) async {
      final backend = _backend()..failing.add(_seriesPath);
      await openMyTeamWith(tester, backend);

      expect(find.text('Ашық тур жоқ'), findsNothing);
      expect(find.byType(LoadFailureView), findsOneWidget);
    });

    testWidgets('в live очки обновляются опросом без действий', (
      tester,
    ) async {
      final backend = _backend(status: 'live');
      final later = _points(status: 'live');
      (later['entries']! as List<Object?>).add(
        _entry(6, player: 11, rule: 'goal', points: 4),
      );
      backend.sequences[_pointsPath] = [_points(status: 'live'), later];
      await openMyTeamWith(tester, backend);
      expect(find.text('10'), findsOneWidget);

      await tester.pump(liveRefreshInterval);
      await tester.pumpAndSettle();

      // Второй гол капитана: (4 + 1 + 4) × 2.
      expect(find.text('18'), findsOneWidget);
    });
  });
}
