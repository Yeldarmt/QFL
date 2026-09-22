import 'dart:convert';
// `Tristate` живёт в `dart:ui`: `package:flutter/semantics.dart` реэкспортирует
// из неё только часть имён, и состояния выбранности среди них нет.
import 'dart:ui' show Tristate;

import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

const _myTeamPath = '/api/v1/fantasy/my-team/';
const _squadPath = '/api/v1/fantasy/my-team/squad/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

final _now = DateTime.utc(2026, 9, 1, 12);

/// Идентификаторы по амплуа: вратари 1–2, защитники 3–7, полузащитники 8–12,
/// нападающие 13–15 — состав §4.1 (2-5-5-3).
const _starters = [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14];
const _bench = [2, 7, 12, 15];
const _captain = 8;
const _vice = 13;

String _position(int id) => switch (id) {
  <= 2 => 'GK',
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
      captain: starter && id == _captain,
      viceCaptain: starter && id == _vice,
      firstName: 'Игрок',
      lastName: 'Номер',
    );

/// Ответ `GET /my-team/` с собранным составом из пятнадцати.
Map<String, Object?> _myTeam({DateTime? deadline}) => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '12.5',
  'chips_used': <String, int>{},
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': fantasyRound(
    deadlineAt: (deadline ?? _now.add(const Duration(days: 3)))
        .toIso8601String(),
    status: 'upcoming',
  ),
  'squad': {
    'rows': [
      for (final id in _starters) _row(id, starter: true),
      for (final (index, id) in _bench.indexed)
        _row(id, starter: false, benchOrder: index + 1),
    ],
    'is_inherited': false,
  },
  'free_transfers': 1,
  'chip': null,
};

/// Ответ `PUT /my-team/squad/`.
Map<String, Object?> _squadUpdated({int transfers = 0, int cost = 0}) => {
  'transfers': {
    'transfers': transfers,
    'cost': cost,
    'free_left': transfers > 0 ? 0 : 1,
  },
  'budget_left': '12.5',
};

Map<String, Object?> _refusal(String code) => {
  'code': code,
  'detail': 'Текст для логов, пользователю не показывается.',
  'fields': null,
};

FakeBackend _backend({int transfers = 0, int cost = 0}) => FakeBackend({
  _myTeamPath: _myTeam(),
  _squadPath: _squadUpdated(transfers: transfers, cost: cost),
});

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  FakeAnalytics? analytics,
}) async {
  // Холст выше телефонного: поле — `ListView`, а он монтирует только видимые
  // карточки, и на 800×600 запасные не попали бы в дерево вовсе. Проверяется
  // здесь правка состава, а не вёрстка на узком экране, — её смотрит
  // рантайм-прогон.
  tester.view.physicalSize = const Size(900, 1800);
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

/// Карточка игрока по фамилии.
Finder _card(int id) => find.text('Номер$id');

/// Тело последнего `PUT` состава.
Map<String, Object?> _lastSquadBody(FakeBackend backend) {
  final request = backend.requests.lastWhere(
    (request) => request.path == _squadPath,
  );
  final data = request.data;
  return jsonDecode(jsonEncode(data)) as Map<String, Object?>;
}

/// Подсказка начатого обмена — то, что осталось от полосы действий.
const _swapHint = 'Ауыстыру үшін екінші ойыншыны таңдаңыз';

Future<void> _tapCard(WidgetTester tester, int id) async {
  await tester.tap(_card(id));
  await tester.pumpAndSettle();
}

/// Открывает панель игрока [id] тапом по его карточке.
Future<void> _openPanel(WidgetTester tester, int id) => _tapCard(tester, id);

/// Начинает обмен игрока [id] из его панели.
///
/// Тап по карточке теперь открывает панель, и обмен начинается её кнопкой —
/// вторым тапом по полю он и завершается (решение 4 kickoff этапа 4 недели 10).
Future<void> _startSwap(WidgetTester tester, int id) async {
  await _openPanel(tester, id);
  await tester.tap(find.widgetWithText(TextButton, 'Орнын ауыстыру'));
  await tester.pumpAndSettle();
}

/// Меняет местами [a] и [b]: обмен из панели первого, тап по второму.
Future<void> _swapCards(WidgetTester tester, int a, int b) async {
  await _startSwap(tester, a);
  await _tapCard(tester, b);
}

/// Переключает представление состава сегментом над полем.
Future<void> _show(WidgetTester tester, String mode) async {
  await tester.tap(find.text(mode));
  await tester.pumpAndSettle();
}

Future<void> _save(WidgetTester tester) async {
  await tester.tap(find.widgetWithText(FilledButton, 'Сақтау'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('нетронутый состав кнопки сохранения не показывает', (
    tester,
  ) async {
    await _open(tester, _backend());

    expect(find.widgetWithText(FilledButton, 'Сақтау'), findsNothing);
    expect(find.text(_swapHint), findsNothing);
  });

  testWidgets('обмен из панели меняет игроков местами и открывает сохранение', (
    tester,
  ) async {
    // Путь к перестановке рядом с перетаскиванием: он же единственный, который
    // виден скринридеру и проверяется без жеста. Начинается он теперь в панели
    // игрока — тап по карточке занят её открытием.
    final backend = _backend();
    await _open(tester, backend);

    await _startSwap(tester, 12);
    // Панель закрылась, а поле сказало, чего ждёт: обмен без объяснения
    // читался бы как «ничего не произошло».
    expect(find.widgetWithText(TextButton, 'Орнын ауыстыру'), findsNothing);
    expect(find.text(_swapHint), findsOneWidget);

    await _tapCard(tester, 9);
    expect(find.text(_swapHint), findsNothing);

    await _save(tester);

    final body = _lastSquadBody(backend);
    expect(body['starters'], contains(12));
    expect(body['starters'], isNot(contains(9)));
    expect(body['bench'], [2, 7, 9, 15]);
    expect(body['captain'], _captain);
    expect(body['vice_captain'], _vice);
  });

  testWidgets('перетаскивание даёт ту же перестановку, что и обмен из панели', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);

    final gesture = await tester.startGesture(tester.getCenter(_card(12)));
    // Перетаскивание начинается по длинному нажатию: карточки лежат в
    // прокручиваемом списке, и жест, начинающийся сразу, отобрал бы у него
    // прокрутку.
    await tester.pump(kLongPressTimeout + const Duration(milliseconds: 100));
    await gesture.moveTo(tester.getCenter(_card(9)));
    await tester.pump();
    await gesture.up();
    await tester.pumpAndSettle();

    await _save(tester);

    final body = _lastSquadBody(backend);
    expect(body['starters'], contains(12));
    expect(body['bench'], [2, 7, 9, 15]);
  });

  testWidgets('перестановка, ломающая схему, не принимается с подсказкой', (
    tester,
  ) async {
    // Вратарь в старте ровно один (§4.1): второй сломал бы схему, и человек
    // узнаёт об этом в момент жеста, а не после сохранения.
    final backend = _backend();
    await _open(tester, backend);

    await _swapCards(tester, 2, 3);

    expect(
      find.text('Негізгі құрамда тек бір қақпашы болуы керек'),
      findsOneWidget,
    );
    expect(find.widgetWithText(FilledButton, 'Сақтау'), findsNothing);
    expect(backend.requestsTo(_squadPath), 0);
  });

  testWidgets('капитаном запасного не назначить', (tester) async {
    await _open(tester, _backend());

    await _openPanel(tester, 12);

    expect(find.text('Капитан негізгі құрамнан таңдалады'), findsOneWidget);
    final button = tester.widget<TextButton>(
      find.widgetWithText(TextButton, 'Капитан ету'),
    );
    expect(button.onPressed, isNull);
  });

  testWidgets('капитан ушёл на скамейку — повязка у вице, сохранение ждёт', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);

    await _swapCards(tester, 12, _captain);

    // Повязка перешла к вице, а место вице опустело: приложение не выбирает
    // за пользователя, чьи очки удвоятся.
    expect(find.text('Вице-капитан етіңіз'), findsOneWidget);
    final blocked = tester.widget<FilledButton>(
      find.widgetWithText(FilledButton, 'Сақтау'),
    );
    expect(blocked.onPressed, isNull);

    await _openPanel(tester, 9);
    await tester.tap(find.widgetWithText(TextButton, 'Вице-капитан ету'));
    await tester.pumpAndSettle();

    expect(find.text('Вице-капитан етіңіз'), findsNothing);
    await _save(tester);

    final body = _lastSquadBody(backend);
    expect(body['captain'], _vice);
    expect(body['vice_captain'], 9);
  });

  testWidgets('успешное сохранение перечитывает команду и гасит кнопку', (
    tester,
  ) async {
    final backend = _backend();
    await _open(tester, backend);
    final reads = backend.requestsTo(_myTeamPath);

    await _swapCards(tester, 12, 9);
    await _save(tester);

    expect(find.text('Құрам сақталды'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Сақтау'), findsNothing);
    // Состав перечитан с сервера: `SquadUpdated` его не содержит, и склейка
    // локальных правок с двумя полями ответа была бы вторым источником правды.
    expect(backend.requestsTo(_myTeamPath), reads + 1);
  });

  testWidgets('трансферы в отчёт попадают ответом сервера, а не оценкой', (
    tester,
  ) async {
    // Число замен и их цену считает движок (`transfers.record_transfers`), и
    // отчёт обязан повторять именно его: клиентская оценка, разошедшаяся с
    // начисленным штрафом, выглядела бы правкой правил, которой не было.
    final analytics = FakeAnalytics();
    await _open(tester, _backend(transfers: 2, cost: 4), analytics: analytics);

    await _swapCards(tester, 12, 9);
    await _save(tester);

    expect(
      analytics.parametersOf('squad_saved'),
      // Состав у команды уже есть — это правка, а не первая сборка.
      {'round': 25, 'is_first': 'false'},
    );
    expect(
      analytics.parametersOf('transfer_made'),
      {'round': 25, 'transfers': 2, 'cost': 4},
    );
  });

  testWidgets('перестановка без замен события о трансферах не даёт', (
    tester,
  ) async {
    final analytics = FakeAnalytics();
    await _open(tester, _backend(), analytics: analytics);

    await _swapCards(tester, 12, 9);
    await _save(tester);

    expect(analytics.countOf('squad_saved'), 1);
    expect(analytics.countOf('transfer_made'), 0);
  });

  testWidgets('закрытый тур: подпись, режим чтения и правки на виду', (
    tester,
  ) async {
    final backend = _backend()
      ..statuses[_squadPath] = [400]
      ..sequences[_squadPath] = [_refusal('round_locked')];
    await _open(tester, backend);

    await _swapCards(tester, 12, 9);
    await _save(tester);

    expect(find.text('Дедлайн өтті: тур құрамы бекітілді'), findsOneWidget);
    // Правки остались на экране под плашкой, а не пропали молча.
    expect(find.text('Өзгерістер сақталмады'), findsOneWidget);
    expect(find.text('Тур жабылды'), findsOneWidget);

    // Экран в режиме чтения, но панель открывается и здесь: после дедлайна
    // цена, форма и календарь нужнее всего — по ним выбирают состав
    // следующего тура (решение 3 kickoff этапа 4 недели 10). Правки в ней нет
    // вовсе, и второго отказа сервером человек не получает.
    await _tapCard(tester, 15);
    expect(find.widgetWithText(TextButton, 'Капитан ету'), findsNothing);
    expect(find.widgetWithText(TextButton, 'Орнын ауыстыру'), findsNothing);
    expect(find.text(_swapHint), findsNothing);
    expect(backend.requestsTo(_squadPath), 1);
  });

  testWidgets('плашка «не сохранено» гаснет, когда правку вернули руками', (
    tester,
  ) async {
    // Иначе она пережила бы саму правку: сообщать «өзгерістер сақталмады» над
    // составом, который снова равен серверному, — неправда.
    final backend = _backend()
      ..statuses[_squadPath] = [400]
      ..sequences[_squadPath] = [_refusal('budget_exceeded')];
    await _open(tester, backend);

    await _swapCards(tester, 12, 9);
    await _save(tester);
    expect(find.text('Өзгерістер сақталмады'), findsOneWidget);

    // Возврат той же перестановки делает состав снова серверным.
    await _swapCards(tester, 9, 12);

    expect(find.text('Өзгерістер сақталмады'), findsNothing);
    expect(find.widgetWithText(FilledButton, 'Сақтау'), findsNothing);
  });

  testWidgets('сохранение в полёте второго запроса не шлёт', (tester) async {
    final backend = _backend()..delay = const Duration(milliseconds: 200);
    await _open(tester, backend);

    await _swapCards(tester, 12, 9);
    await tester.tap(find.widgetWithText(FilledButton, 'Сақтау'));
    await tester.pump();
    // Кнопка на время запроса недоступна: двойной тап по «сохранить» — самый
    // частый способ отправить одно и то же тело дважды.
    await tester.tap(find.byType(FilledButton), warnIfMissed: false);
    await tester.pumpAndSettle();

    expect(backend.requestsTo(_squadPath), 1);
  });

  testWidgets('уход в соседний таб спрашивает про несохранённое', (
    tester,
  ) async {
    await _open(tester, _backend());

    await _swapCards(tester, 12, 9);
    await tester.tap(find.text('Матчтар').last);
    await tester.pumpAndSettle();

    expect(find.text('Сақталмаған өзгерістер'), findsOneWidget);

    // «Остаться» возвращает на экран вместе с правками.
    await tester.tap(find.widgetWithText(TextButton, 'Қалу'));
    await tester.pumpAndSettle();
    expect(find.widgetWithText(FilledButton, 'Сақтау'), findsOneWidget);

    await tester.tap(find.text('Матчтар').last);
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(TextButton, 'Шығу'));
    await tester.pumpAndSettle();

    // Правки выброшены: вернувшись, человек видит серверный состав, а не то,
    // от чего только что отказался.
    await tester.tap(find.text('Фэнтези').last);
    await tester.pumpAndSettle();
    expect(find.widgetWithText(FilledButton, 'Сақтау'), findsNothing);
  });

  testWidgets('без правок уход ничего не спрашивает', (tester) async {
    await _open(tester, _backend());

    await tester.tap(find.text('Матчтар').last);
    await tester.pumpAndSettle();

    expect(find.text('Сақталмаған өзгерістер'), findsNothing);
  });
  testWidgets('повязка, назначенная в списке, доезжает до сохранения', (
    tester,
  ) async {
    // Главный критерий этапа: список правит ТОТ ЖЕ состав. Проверяется не
    // картинка списка, а то, что правка из него уходит в тело запроса, —
    // второй источник правды о составе иначе и заметить было бы нечем.
    final backend = _backend();
    await _open(tester, backend);

    await _show(tester, 'Тізім');
    expect(find.byType(SquadSlot), findsNothing);

    await _openPanel(tester, 9);
    await tester.tap(find.widgetWithText(TextButton, 'Капитан ету'));
    await tester.pumpAndSettle();

    // Обратно на поле — и сохраняет уже оно: правка принадлежит составу, а не
    // представлению, в котором её сделали.
    await _show(tester, 'Алаң');
    expect(find.byType(SquadSlot), findsWidgets);
    await _save(tester);

    expect(_lastSquadBody(backend)['captain'], 9);
  });

  testWidgets('замена, сделанная в списке, видна на поле без перезагрузки', (
    tester,
  ) async {
    // Обмен идёт тем же путём, что на поле: кнопка в панели и тап по второму
    // игроку — в списке по его строке. Перетаскивания в списке нет вовсе
    // (решение kickoff этапа 5 недели 10).
    final backend = _backend();
    await _open(tester, backend);

    await _show(tester, 'Тізім');
    await _swapCards(tester, 12, 9);
    await _show(tester, 'Алаң');
    await _save(tester);

    final body = _lastSquadBody(backend);
    expect(body['starters'], contains(12));
    expect(body['starters'], isNot(contains(9)));
  });

  testWidgets('выбор представления переживает уход на соседний таб', (
    tester,
  ) async {
    // Критерий приёмки этапа. Режим живёт провайдером именно поэтому: экран
    // команды собирается заново на каждом перечитывании, и локальное поле
    // теряло бы выбор молча.
    await _open(tester, _backend());

    await _show(tester, 'Тізім');
    await tester.tap(find.text('Матчтар').last);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Фэнтези').last);
    await tester.pumpAndSettle();

    expect(find.byType(SquadSlot), findsNothing);
    expect(find.text('Номер9'), findsOneWidget);
  });

  testWidgets('переключатель звучит скринридеру выбором одного из двух', (
    tester,
  ) async {
    // Критерий приёмки этапа. «Звучит как переключатель» — это не интонация, а
    // флаги узла: кнопка во взаимоисключающей группе с состоянием
    // выбранности. Их даёт сам `SegmentedButton`, и тест держит именно их:
    // подмени его парой обычных кнопок — экран потерял бы «выбрано из двух»
    // молча, без единого падения.
    await _open(tester, _backend());

    SemanticsData dataOf(String label) =>
        tester.getSemantics(find.text(label)).getSemanticsData();

    expect(dataOf('Алаң').flagsCollection.isButton, isTrue);
    expect(dataOf('Алаң').flagsCollection.isInMutuallyExclusiveGroup, isTrue);
    expect(dataOf('Алаң').flagsCollection.isSelected, Tristate.isTrue);
    expect(dataOf('Тізім').flagsCollection.isSelected, Tristate.isFalse);

    // Выбор переехал — вместе с ним переехало и состояние узла.
    await _show(tester, 'Тізім');
    expect(dataOf('Тізім').flagsCollection.isSelected, Tristate.isTrue);
    expect(dataOf('Алаң').flagsCollection.isSelected, Tristate.isFalse);
  });
}
