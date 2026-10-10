import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fantasy_nav.dart';
import '../../support/fixtures.dart';

/// Дом фэнтези (§6.3, снимок FPL недели 11).
///
/// Проверяются критерии приёмки этапа 3: показана ли тройка «среднее — мои
/// очки — максимум» за последний подведённый тур, объяснён ли неподведённый
/// тур вместо нуля, ведёт ли дом к заведению команды вместо нулей, гаснут ли
/// кнопки правки состава без открытого тура и уводит ли кнопка трансферов на
/// свой экран. Сами числа сводки проверены об живой агрегат
/// (`backend/tests/test_fantasy_round_summary.py`).
const _myTeamPath = '/api/v1/fantasy/my-team/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _pricesPath = '/api/v1/fantasy/players/';
const _teamsPath = '/api/v1/teams/';
const _summaryPath = '/api/v1/fantasy/rounds/25/summary/';
const _pointsPath = '/api/v1/fantasy/rounds/25/points/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

/// Между дедлайном тура 25 и дедлайном тура 26: тур 25 — последний подведённый.
final _now = DateTime.utc(2026, 9, 15, 12);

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

Map<String, Object?> _myTeam({
  bool openRound = true,
  String deadlineAt = '2026-09-22T12:00:00.000Z',
}) => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '2.0',
  'chips_used': <String, int>{},
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': openRound
      ? fantasyRound(
          id: 79,
          round: 26,
          deadlineAt: deadlineAt,
          status: 'upcoming',
        )
      : null,
  'squad': null,
  'free_transfers': openRound ? 1 : null,
  'transfer_baseline': openRound ? <int>[] : null,
  'chip': null,
};

Map<String, Object?> _summary({
  int? average = 17,
  int? highest = 47,
  int? myTotal = 10,
}) => {
  'round': 25,
  'average': average,
  'highest': highest,
  'highest_team': highest == null
      ? null
      : {
          'id': 12,
          'name': 'Көшбасшы',
          'emblem_symbol': 'star',
          'emblem_color': 'crimson',
        },
  'my_total': myTotal,
  'teams': 31,
};

FakeBackend _backend({
  bool openRound = true,
  bool hasTeam = true,
  Map<String, Object?>? summary,
  String deadlineAt = '2026-09-22T12:00:00.000Z',
}) {
  final backend = FakeBackend({
    // Команды нет — бэкенд отвечает 404 с кодом `team_not_found`, а не пустым
    // телом: то же состояние, с которого начинают все на «Моей команде».
    _myTeamPath: hasTeam
        ? _myTeam(openRound: openRound, deadlineAt: deadlineAt)
        : {
            'code': 'team_not_found',
            'detail': 'Текст для логов, пользователю не показывается.',
            'fields': null,
          },
    _seriesPath: _series(),
    _pricesPath: <Object?>[],
    _teamsPath: <Object?>[],
    _summaryPath: summary ?? _summary(),
  });
  if (!hasTeam) backend.statuses[_myTeamPath] = [404];
  return backend;
}

Future<void> _openHome(
  WidgetTester tester,
  FakeBackend backend, {
  DateTime Function()? now,
}) async {
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend,
    tokens: _tokens,
    now: now ?? () => _now,
  );
  // Дом — корень таба (гейт 1 недели 11): открывается самим табом.
  await openFantasyTab(tester);
}

void main() {
  testWidgets('дом показывает тройку за последний подведённый тур', (
    tester,
  ) async {
    await _openHome(tester, _backend());

    // Тур 25, а не открытый 26: очки смотрят за сыгранный тур — тот же выбор,
    // что и на экране очков (`roundToShow`). Два раздела с разными
    // заголовками: итоги 25-го и ждущий дедлайна 26-й.
    expect(find.text('25-тур қорытындысы'), findsOneWidget);
    expect(find.text('26-тур'), findsOneWidget);
    expect(find.text('25-тур'), findsNothing);
    expect(find.text('Орташа'), findsOneWidget);
    expect(find.text('17'), findsOneWidget);
    expect(find.text('10'), findsOneWidget);
    expect(find.text('47'), findsOneWidget);
    // Максимум подписан командой: без неё стрелка вела бы в никуда.
    expect(find.text('Көшбасшы'), findsOneWidget);
  });

  testWidgets('до дедлайна первого тура блока итогов нет, тур назван раз', (
    tester,
  ) async {
    // Серия, в которой не прошёл ни один дедлайн: итогов подводить нечего.
    final backend = _backend()
      ..responses[_seriesPath] = fantasySeries(
        rounds: [
          fantasyRound(
            id: 79,
            round: 26,
            deadlineAt: '2026-09-22T12:00:00.000Z',
            status: 'upcoming',
          ),
        ],
      );
    await _openHome(tester, backend);

    expect(find.text('26-тур'), findsOneWidget);
    expect(find.text('Дедлайнға дейін'), findsOneWidget);
    expect(find.text('26-тур қорытындысы'), findsNothing);
    expect(find.text('Ұпайлар әлі есептелген жоқ'), findsNothing);
    expect(find.text('Орташа'), findsNothing);
  });

  testWidgets('неподведённый тур объясняется, а не показывает ноль', (
    tester,
  ) async {
    await _openHome(
      tester,
      _backend(summary: _summary(average: null, highest: null, myTotal: null)),
    );

    expect(find.text('Ұпайлар әлі есептелген жоқ'), findsOneWidget);
    expect(find.text('0'), findsNothing);
  });

  testWidgets('без команды дом зовёт её завести', (tester) async {
    await _openHome(tester, _backend(hasTeam: false));

    expect(find.text('Команда әлі жоқ'), findsOneWidget);
    expect(find.text('Команда құру'), findsOneWidget);
    // Нулей вместо чисел на доме нет: тур не при чём, команды просто нет.
    expect(find.text('Орташа'), findsNothing);
  });

  testWidgets('без открытого тура кнопки правки состава неактивны', (
    tester,
  ) async {
    await _openHome(tester, _backend(openRound: false));

    final pickTeam = tester.widget<FilledButton>(
      find.widgetWithText(FilledButton, 'Құрамды таңдау'),
    );
    final transfers = tester.widget<OutlinedButton>(
      find.widgetWithText(OutlinedButton, 'Трансферлер'),
    );
    final recap = tester.widget<OutlinedButton>(
      find.widgetWithText(OutlinedButton, 'Тур қорытындысы'),
    );

    expect(transfers.onPressed, isNull);
    // Состав открывается всегда: дом — единственный вход в него, и неактивная
    // кнопка означала бы, что между турами свой состав нельзя посмотреть.
    expect(pickTeam.onPressed, isNotNull);
    // Расшифровка смотрит в прошлое и открытого тура не требует.
    expect(recap.onPressed, isNotNull);
    // Блока дедлайна без открытого тура нет.
    expect(find.text('Дедлайнға дейін'), findsNothing);
  });

  testWidgets('дедлайн следующего тура виден на доме', (tester) async {
    await _openHome(tester, _backend());

    expect(find.text('26-тур'), findsOneWidget);
    expect(find.text('Дедлайнға дейін'), findsOneWidget);
  });

  testWidgets('кнопка трансферов уводит на свой экран, возврат — на дом', (
    tester,
  ) async {
    await _openHome(tester, _backend());

    await tester.tap(find.widgetWithText(OutlinedButton, 'Трансферлер'));
    await tester.pumpAndSettle();
    expect(find.text('Трансферлер'), findsWidgets);

    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();
    expect(find.text('Орташа'), findsOneWidget);
  });

  testWidgets('гость видит на доме приглашение войти', (tester) async {
    // Дом — первое, что видит открывший таб (§4.5): без аккаунта это
    // приглашение войти, а не тройка и не кнопки.
    await pumpApp(tester, backend: _backend());
    await openFantasyTab(tester);

    expect(find.text('Аккаунт қажет'), findsOneWidget);
    expect(find.text('Орташа'), findsNothing);
    expect(find.widgetWithText(FilledButton, 'Құрамды таңдау'), findsNothing);
  });

  testWidgets('максимум уводит в расшифровку команды-лидера', (tester) async {
    final backend = _backend();
    await _openHome(tester, backend);

    await tester.tap(find.text('47'));
    await tester.pumpAndSettle();

    // Спрошена расшифровка ЧУЖОЙ команды — той, чей итог показан максимумом.
    // Без её идентификатора в сводке (решение этапа 2) стрелка вела бы в
    // никуда, поэтому проверяется именно запрос, а не открытый экран.
    final asked = backend.requests.where(
      (request) =>
          request.path == _pointsPath && request.queryParameters['team'] == 12,
    );
    expect(asked, isNotEmpty);
  });

  testWidgets('дом открыт ПОСЛЕ дедлайна — кнопки правки неактивны сразу', (
    tester,
  ) async {
    // Найдено финальным ревью недели 11 при сведении трёх копий правила в
    // одно: отсчёт зовёт `onExpired` на ПЕРЕХОДЕ, а у дома, открытого после
    // дедлайна, перехода не будет — кнопка трансферов оставалась живой и вела
    // на экран, который уже только читается.
    final backend = _backend(
      deadlineAt: _now.subtract(const Duration(minutes: 5)).toIso8601String(),
    );
    await _openHome(tester, backend);

    expect(
      tester
          .widget<OutlinedButton>(
            find.widgetWithText(OutlinedButton, 'Трансферлер'),
          )
          .onPressed,
      isNull,
      reason: 'дедлайн позади, а кнопка трансферов активна',
    );
    expect(find.text('Тур жабылды'), findsOneWidget);
    await tester.pumpAndSettle();
  });

  testWidgets('дедлайн прошёл при открытом доме — кнопки правки гаснут', (
    tester,
  ) async {
    // Перезагрузки при этом нет: момент дедлайна известен и без сервера, а
    // запрос в эту секунду замораживал бы дом на слабой сети ровно тогда,
    // когда тур уже закрыт (то же правило, что на «Моей команде»).
    var now = _now;
    final backend = _backend(
      deadlineAt: _now.add(const Duration(seconds: 30)).toIso8601String(),
    );
    await _openHome(tester, backend, now: () => now);

    expect(
      tester
          .widget<OutlinedButton>(
            find.widgetWithText(OutlinedButton, 'Трансферлер'),
          )
          .onPressed,
      isNotNull,
    );
    final asked = backend.requestsTo(_myTeamPath);

    now = _now.add(const Duration(minutes: 1));
    await tester.pump(const Duration(seconds: 1));
    // Второй кадр: о закрытии тура отсчёт сообщает экрану ПОСЛЕ кадра
    // (`DeadlineCountdown._notifyExpired`).
    await tester.pump();

    expect(
      tester
          .widget<OutlinedButton>(
            find.widgetWithText(OutlinedButton, 'Трансферлер'),
          )
          .onPressed,
      isNull,
    );
    // Отсчёт остался и объясняет словами, почему кнопки погасли.
    expect(find.text('Тур жабылды'), findsOneWidget);
    expect(backend.requestsTo(_myTeamPath), asked);

    // Дать отсчёту доработать свой тик: без этого тест уходит, оставив
    // периодический таймер виджета в полёте.
    await tester.pumpAndSettle();
  });

  testWidgets('без сети дом объясняет отказ, а не показывает пустую тройку', (
    tester,
  ) async {
    // Кеша у фэнтези нет by design (решение недели 6): дом обязан сказать,
    // почему чисел нет.
    final backend = _backend()..offline = true;
    await _openHome(tester, backend);

    expect(find.text('Байланыс жоқ'), findsOneWidget);
    expect(find.text('Орташа'), findsNothing);
  });
}
