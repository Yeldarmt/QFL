import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/widgets/player_avatar.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

/// Панель игрока: то, что открывается тапом по карточке места (§4.1, снимок
/// FPL `17.17.47.jpg`). Заменила собой полосу действий — её тесты живут в
/// `squad_edit_test.dart`, здесь проверяется содержимое панели.
const _myTeamPath = '/api/v1/fantasy/my-team/';
const _pricesPath = '/api/v1/fantasy/players/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _teamsPath = '/api/v1/teams/';
const _playerPath = '/api/v1/players/3/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

final _now = DateTime.utc(2026, 9, 1, 12);

/// Клубы справочника: из него панель берёт НАЗВАНИЯ соперников — туры серии
/// несут только идентификаторы (контракт этапа 1 недели 10).
final List<Map<String, Object?>> _clubs = [
  team(1, 'Қайрат', shortName: 'КАЙ'),
  team(2, 'Астана', shortName: 'АСТ'),
  team(3, 'Тобыл', shortName: 'ТОБ'),
  team(4, 'Ақтөбе', shortName: 'АҚТ'),
];

String _position(int id) => switch (id) {
  <= 2 => 'GK',
  <= 7 => 'DEF',
  <= 12 => 'MID',
  _ => 'FWD',
};

const _starters = [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14];
const _bench = [2, 7, 12, 15];

/// Клуб игрока: первый — «Қайрат», остальные разведены по справочнику, чтобы
/// соперники у них были разные.
int _clubOf(int id) => id == 1 ? 1 : (id % 4) + 1;

Map<String, Object?> _row(int id, {required bool starter, int? benchOrder}) =>
    squadRow(
      id,
      position: _position(id),
      starter: starter,
      benchOrder: benchOrder,
      club: team(_clubOf(id), 'Клуб ${_clubOf(id)}'),
      firstName: 'Игрок',
      lastName: 'Номер',
    );

/// Строка прайс-листа игрока [id] — то, из чего панель берёт всё, кроме
/// соперников: цену, показатели, форму по турам и готовность.
Map<String, Object?> _price(
  int id, {
  String price = '7.5',
  List<int?> form = const [],
  List<int> formRounds = const [],
  Map<String, Object?>? availability,
}) => {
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
  'club': team(_clubOf(id), 'Клуб ${_clubOf(id)}'),
  'price': price,
  'position': _position(id),
  ...emptyPriceShowcase,
  'points': 42,
  'form': form,
  'form_round_numbers': formRounds,
  'form_average': 5.5,
  'ownership': 12.3,
  'availability': availability,
};

/// Туры серии: 23 и 24 сыграны, 25 открыт, 26–28 впереди.
///
/// Пары клубов — в турах, как их отдаёт бэкенд: «Қайрат» (1) играет с 2, 3 и 4
/// по очереди, дома и в гостях.
List<Map<String, Object?>> _rounds() => [
  fantasyRound(
    id: 71,
    round: 23,
    fixtures: [roundFixture(id: 1, home: 1, away: 2)],
  ),
  fantasyRound(
    id: 72,
    round: 24,
    fixtures: [roundFixture(id: 2, home: 3, away: 1)],
  ),
  fantasyRound(
    id: 73,
    status: 'upcoming',
    fixtures: [roundFixture(id: 3, home: 1, away: 4)],
  ),
  fantasyRound(
    id: 74,
    round: 26,
    status: 'upcoming',
    fixtures: [roundFixture(id: 4, home: 2, away: 1)],
  ),
  // Тур без матча у «Қайрата»: пустой тур — законное состояние календаря.
  fantasyRound(id: 75, round: 27, status: 'upcoming', fixtures: []),
  fantasyRound(
    id: 76,
    round: 28,
    status: 'upcoming',
    fixtures: [roundFixture(id: 5, home: 1, away: 3)],
  ),
];

Map<String, Object?> _series({bool injuries = true}) => {
  'id': 1,
  'name': 'Күзгі сериясы',
  'name_ru': 'Осенняя серия',
  'season': 2026,
  'start_round': 23,
  'end_round': 30,
  'budget': '100.0',
  'wildcard_available': false,
  'injuries_supported': injuries,
  'current_round': fantasyRound(id: 73, status: 'upcoming'),
  'rounds': _rounds(),
};

Map<String, Object?> _myTeam({DateTime? deadline}) => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '12.5',
  'chips_used': <String, int>{},
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': fantasyRound(
    id: 73,
    deadlineAt: (deadline ?? _now.add(const Duration(days: 3)))
        .toIso8601String(),
    status: 'upcoming',
    fixtures: [roundFixture(id: 3, home: 1, away: 4)],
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

FakeBackend _backend({
  List<Map<String, Object?>>? prices,
  bool injuries = true,
}) => FakeBackend({
  _myTeamPath: _myTeam(),
  _seriesPath: _series(injuries: injuries),
  _teamsPath: _clubs,
  // Экран игрока, куда ведёт кнопка «Толық профиль»: без него переход
  // проверялся бы по отсутствию панели, а не по приходу на экран.
  // Статистика сезона обязательна в контракте профиля: без неё ответ не
  // разбирается вовсе, и экран показал бы отказ загрузки вместо игрока.
  _playerPath: player(
    id: 3,
    name: 'Игрок Номер3',
    position: 'DEF',
    seasonStats: [seasonStats()],
  ),
  _pricesPath:
      prices ??
      [
        // Форма первого игрока покрывает четыре тура: панель показывает три
        // последних, и лишний тур проверяет, что она их отрезает.
        _price(
          1,
          form: const [2, null, 6, 9],
          formRounds: const [21, 22, 23, 24],
        ),
        for (final id in [..._starters, ..._bench])
          if (id != 1) _price(id),
      ],
});

Future<void> _open(WidgetTester tester, FakeBackend backend) async {
  // Холст выше телефонного: поле — список, и на 800×600 скамейка не попала бы
  // в дерево вовсе. Вёрстку панели на настоящей ширине смотрит прогон на
  // устройстве.
  tester.view.physicalSize = const Size(900, 1800);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(tester, backend: backend, tokens: _tokens, now: () => _now);
  await tester.tap(find.text('Фэнтези').last);
  await tester.pumpAndSettle();
}

/// Открывает панель игрока [id] тапом по его карточке.
Future<void> _openPanel(WidgetTester tester, int id) async {
  await tester.tap(find.text('Номер$id'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('тап по игроку открывает панель с ценой и показателями', (
    tester,
  ) async {
    await _open(tester, _backend());
    await _openPanel(tester, 1);

    // Имя целиком, а не фамилия с карточки: в панели место есть.
    expect(find.text('Игрок Номер1'), findsOneWidget);
    expect(find.text('12,5 млн'), findsNothing);
    // Цена и показатели — из прайс-листа, который экран держит и так.
    expect(find.textContaining('7,5'), findsWidgets);
    expect(find.textContaining('12,3'), findsWidgets);
    // Фото в шапке — строчного размера: крупного варианта контракт состава не
    // несёт (решение 2 kickoff этапа 4 недели 10).
    expect(find.byType(PlayerAvatar), findsWidgets);
    // Экран под панелью остался: состав виден, пока принимается решение.
    expect(find.text('Номер3'), findsWidgets);
  });

  testWidgets('форма показывает прошедшие туры с соперниками и очками', (
    tester,
  ) async {
    await _open(tester, _backend());
    await _openPanel(tester, 1);

    expect(find.text('Өткен турлар'), findsOneWidget);
    // Три последних тура формы из четырёх присланных: 22, 23 и 24.
    expect(find.text('22-тур'), findsOneWidget);
    expect(find.text('23-тур'), findsOneWidget);
    expect(find.text('24-тур'), findsOneWidget);
    expect(find.text('21-тур'), findsNothing);

    // Соперник берётся у ТУРА и подписывается справочником: в 23-м «Қайрат»
    // дома с «Астаной», в 24-м — в гостях у «Тобыла».
    expect(find.text('АСТ (Ү)'), findsOneWidget);
    expect(find.text('ТОБ (Қ)'), findsOneWidget);
    // Тур, о котором серия ничего не знает, остаётся без соперника, но с
    // очками: строка формы существует, подписать её нечем.
    expect(find.text('Матч жоқ'), findsWidgets);
    // Пропущенный тур — прочерк, а не ноль.
    expect(find.text('—'), findsWidgets);
  });

  testWidgets('ближайшие матчи идут после открытого тура, а не с него', (
    tester,
  ) async {
    await _open(tester, _backend());
    await _openPanel(tester, 1);

    expect(find.text('Келесі матчтар'), findsOneWidget);
    // Открытый 25-й в список не входит: его соперник стоит на карточке места,
    // под фамилией.
    expect(find.text('25-тур'), findsNothing);
    expect(find.text('26-тур'), findsOneWidget);
    expect(find.text('27-тур'), findsOneWidget);
    expect(find.text('28-тур'), findsOneWidget);
    // В 26-м «Қайрат» в гостях у «Астаны», в 27-м матча нет вовсе.
    expect(find.text('АСТ (Қ)'), findsOneWidget);
  });

  testWidgets(
    'капитан из панели: повязка на поле и состав помечен изменённым',
    (
      tester,
    ) async {
      await _open(tester, _backend());
      await _openPanel(tester, 3);

      await tester.tap(find.widgetWithText(TextButton, 'Капитан ету'));
      await tester.pumpAndSettle();

      // Панель закрылась: состав под ней изменился, и оставленная открытой она
      // показывала бы игрока в роли, которой у него уже нет.
      expect(find.text('Өткен турлар'), findsNothing);
      expect(find.text('К'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Сақтау'), findsOneWidget);
    },
  );

  testWidgets('у запасного повязки недоступны и сказано почему', (
    tester,
  ) async {
    await _open(tester, _backend());
    await _openPanel(tester, 12);

    expect(find.text('Капитан негізгі құрамнан таңдалады'), findsOneWidget);
    final captain = tester.widget<TextButton>(
      find.widgetWithText(TextButton, 'Капитан ету'),
    );
    expect(captain.onPressed, isNull);
    // Уход в трансферы запасному доступен: трансфер к стартовому составу
    // отношения не имеет — меняется набор пятнадцати.
    final transfers = tester.widget<TextButton>(
      find.widgetWithText(TextButton, 'Трансферлерге өту'),
    );
    expect(transfers.onPressed, isNotNull);
  });

  testWidgets('панель «Моей команды» уводит в трансферы, а не меняет игрока', (
    tester,
  ) async {
    // Решение kickoff этапа 1 недели 11: замена уехала на свой экран целиком.
    // Панель отсюда только ведёт туда — иначе человек, пришедший менять
    // игрока, упирался бы в тупик.
    await _open(tester, _backend());
    await _openPanel(tester, 3);

    expect(find.widgetWithText(TextButton, 'Ауыстыру'), findsNothing);
    await tester.tap(find.widgetWithText(TextButton, 'Трансферлерге өту'));
    await tester.pumpAndSettle();

    // Пришли на экран трансферов, а не открыли прайс-лист поверх поля.
    expect(find.text('Трансферлер'), findsWidgets);
    expect(find.text('Бағасы'), findsOneWidget);
    expect(find.byType(DraggableScrollableSheet), findsNothing);
  });

  testWidgets('«Толық профиль» уводит на экран игрока', (tester) async {
    // Переход делает ЭКРАН, а не панель: её контекст к этому моменту уже
    // разбирается вместе с закрывшимся листом (находка pro-review этапа 4).
    await _open(tester, _backend());
    await _openPanel(tester, 3);

    await tester.tap(find.widgetWithText(TextButton, 'Толық профиль'));
    await tester.pumpAndSettle();

    // Пришли на экран игрока: он показывает то, чего нет ни на поле, ни в
    // панели, — страну и номер на футболке.
    expect(find.text('Казахстан'), findsOneWidget);
    expect(find.text('Өткен турлар'), findsNothing);
  });

  testWidgets('на закрытом туре профиль остаётся, а правки нет', (
    tester,
  ) async {
    // Решение 3 kickoff: после дедлайна панель про факты. Уход в профиль —
    // тоже чтение, и запирать его вместе с правками значило бы придумать
    // правило, которого в §4.1 нет.
    final backend = _backend()
      ..responses[_myTeamPath] = _myTeam(
        deadline: _now.subtract(const Duration(hours: 1)),
      );
    await _open(tester, backend);
    await _openPanel(tester, 3);

    expect(find.text('Тур жабылды'), findsWidgets);
    expect(find.widgetWithText(TextButton, 'Капитан ету'), findsNothing);
    expect(find.widgetWithText(TextButton, 'Толық профиль'), findsOneWidget);
  });

  testWidgets('без сведений о готовности панель говорит это, а не молчит', (
    tester,
  ) async {
    // Правило недели 8: молчание, прочитанное как здоровье, стоит
    // пользователю очков тура.
    await _open(tester, _backend());
    await _openPanel(tester, 3);

    expect(find.text('Дайындығы туралы мәлімет жоқ'), findsOneWidget);
  });

  testWidgets('источник травм молчит — панель говорит об источнике', (
    tester,
  ) async {
    await _open(tester, _backend(injuries: false));
    await _openPanel(tester, 3);

    expect(
      find.text(
        'Дереккөз жарақаттар туралы хабарламайды: белгісі жоқ ойыншы сау '
        'деген сөз емес.',
      ),
      findsOneWidget,
    );
    expect(find.text('Дайындығы туралы мәлімет жоқ'), findsNothing);
  });

  testWidgets('игрока нет в прайс-листе — панель говорит, а не молчит', (
    tester,
  ) async {
    // Прайс-лист не доехал: ни цены, ни показателей, ни статистики. Панель при
    // этом открывается — имя, амплуа и клуб у неё есть из состава.
    await _open(tester, _backend(prices: []));
    await _openPanel(tester, 3);

    expect(find.text('Игрок Номер3'), findsOneWidget);
    expect(find.text('Серия бойынша мәлімет әлі жоқ'), findsOneWidget);
    expect(find.text('Ойнаған туры жоқ'), findsOneWidget);
  });
}
