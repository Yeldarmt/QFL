import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/features/fantasy/widgets/assembly_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';
import '../../support/picker.dart';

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
  Map<String, Object?> showcase = const {},
}) => {
  'id': id,
  'player': {
    'id': id,
    'name': 'Игрок Номер$id',
    'first_name': 'Игрок',
    'last_name': 'Номер$id',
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
  'price': price,
  'position': position,
  ...emptyPriceShowcase,
  ...showcase,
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

Map<String, Object?> _series({bool wildcard = false, bool injuries = false}) =>
    {
      'id': 1,
      'name': 'Күзгі сериясы',
      'name_ru': 'Осенняя серия',
      'season': 2026,
      'start_round': 23,
      'end_round': 30,
      'budget': '100.0',
      'wildcard_available': wildcard,
      'injuries_supported': injuries,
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

/// Команда без состава: с неё начинают все (§10 DoD).
Map<String, Object?> _myTeam() => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '100.0',
  'chips_used': <String, int>{},
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': {
    'id': 78,
    'round': 25,
    'deadline_at': _now.add(const Duration(days: 3)).toIso8601String(),
    'status': 'upcoming',
    'fixtures': const <Map<String, Object?>>[],
  },
  'squad': null,
  'free_transfers': 1,
  'transfer_baseline': <int>[],
  'chip': null,
};

FakeBackend _backend({
  List<Map<String, Object?>>? prices,
  bool injuries = false,
}) => FakeBackend({
  _myTeamPath: _myTeam(),
  _pricesPath: prices ?? _prices(),
  _seriesPath: _series(injuries: injuries),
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
  CacheDatabase? database,
  Size canvas = const Size(900, 2200),
}) async {
  // Холст по умолчанию выше телефонного: и поле, и лист выбора — списки, а они
  // монтируют только видимое, и на телефонной высоте тесты сбора упирались бы
  // в прокрутку вместо проверяемого. Вёрстку на настоящей ширине смотрит
  // отдельный тест — он передаёт свой [canvas].
  tester.view.physicalSize = canvas;
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend,
    tokens: _tokens,
    now: () => _now,
    analytics: analytics,
    // База кеша задаётся снаружи там, где проверяется ПЕРЕЖИВАНИЕ перезапуска:
    // без неё каждый `pumpApp` поднимает свою, и «холодный старт на тёплом
    // кеше» оказывается стартом на пустом.
    database: database,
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
  await scrollPickerTo(tester, find.text('Игрок Номер$id'));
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

    await scrollPickerTo(tester, find.text('Игрок Номер20'));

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

  testWidgets(
    'строка несёт очки, форму и владение, а пустое поле — прочерком',
    (
      tester,
    ) async {
      await _open(
        tester,
        _backend(
          prices: [
            _price(
              1,
              position: 'GK',
              club: 1,
              showcase: const {
                'points': 42,
                'form': [5, null, 8],
                'form_round_numbers': [23, 24, 25],
                'form_average': 6.5,
                'ownership': 12.3,
              },
            ),
            _price(2, position: 'GK', club: 2),
          ],
        ),
      );
      await _openSlot(tester, 0);

      // Числа сверяются по вхождению, а не целиком: разделитель дробной части и
      // пробел перед знаком процента задаёт локаль, и зашить их в ожидание
      // значило бы проверять тут `intl`, а не строку прайс-листа.
      expect(find.text('42'), findsOneWidget);
      expect(find.textContaining('6,5'), findsOneWidget);
      expect(find.textContaining('12,3'), findsOneWidget);
      // Подписи показателей текстом на экране не стоят — решение заказчика от
      // 2026-09-17 о высоте строки: со подписями на экран помещалось 4,5
      // игрока вместо 5,5. Потерей перевода это не стало, и проверяется здесь
      // именно это: подпись из ARB несёт семантика, и скринридер читает «Ұпай:
      // 42», а не голое «42».
      expect(find.text('Ұпай'), findsNothing);
      expect(
        tester.getSemantics(find.text('42')),
        matchesSemantics(label: 'Ұпай', value: '42'),
      );
      // У второго игрока сведений нет вовсе — три прочерка вместо трёх нулей:
      // ноль в очках означал бы «сыграл и ничего не заработал».
      expect(find.text('—'), findsNWidgets(3));
    },
  );

  testWidgets('пропуск тура виден в строке до выбора, а травма — нет', (
    tester,
  ) async {
    await _open(
      tester,
      _backend(
        prices: [
          _price(
            1,
            position: 'GK',
            club: 1,
            showcase: const {
              'availability': {
                'status': 'suspended',
                'origin': 'derived',
                'note': '',
                'source_status': '',
              },
            },
          ),
          _price(
            2,
            position: 'GK',
            club: 2,
            showcase: const {
              'availability': {
                'status': 'injured',
                'origin': 'source',
                'note': '',
                'source_status': 'injured',
              },
            },
          ),
        ],
      ),
    );
    await _openSlot(tester, 0);

    // Дисквалификация — пропуск наверняка, и он стоит в строке. Травма — риск,
    // а не факт: пометь её тем же знаком, и экран отговаривал бы от игрока,
    // который выйдет в основе. Её человек читает в развороте с источником.
    expect(find.text('Турды өткізеді'), findsOneWidget);
  });

  testWidgets('разворот показывает готовность с источником и не берёт игрока', (
    tester,
  ) async {
    await _open(
      tester,
      _backend(
        prices: [
          _price(
            1,
            position: 'GK',
            club: 1,
            showcase: const {
              'availability': {
                'status': 'injured',
                'origin': 'manual',
                'note': 'вернётся через две недели',
                'source_status': '',
              },
            },
          ),
        ],
      ),
    );
    await _openSlot(tester, 0);
    await tester.tap(find.byTooltip('Толығырақ'));
    await tester.pumpAndSettle();

    expect(find.text('Турға дайындығы'), findsOneWidget);
    expect(find.text('Жарақат'), findsOneWidget);
    // Источник статуса едет рядом со значением: «отметил администратор» и
    // «сообщил источник» — утверждения разной надёжности (§4.3).
    expect(find.text('Әкімші белгіледі'), findsOneWidget);
    // Заметки администратора в интерфейсе нет: она одноязычна и в казахском
    // интерфейсе приехала бы на языке ввода (решение kickoff этапа 6).
    expect(find.textContaining('вернётся'), findsNothing);
    // Разворот — не выбор: лист остался открытым, игрок на поле не встал.
    expect(find.text('Ойыншы таңдау'), findsOneWidget);
  });

  testWidgets('порядок по форме уезжает на бэкенд, а не считается на клиенте', (
    tester,
  ) async {
    final backend = _backend(
      prices: [
        _price(1, position: 'GK', club: 1, showcase: const {'form_average': 1}),
        _price(2, position: 'GK', club: 2, showcase: const {'form_average': 9}),
      ],
    );
    await _open(tester, backend);
    await _openSlot(tester, 0);

    await tester.tap(find.text('Алдымен қымбаттары'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Алдымен формасы жақсылары').last);
    await tester.pumpAndSettle();

    expect(_lastPriceQuery(backend)['sort'], '-form');
    // Порядок остался тем, в котором ответил бэкенд, хотя по форме первым
    // должен был бы идти второй: сортировать здесь заново значило бы завести
    // второй порядок, расходящийся с серверным на равных значениях.
    final names = tester
        .widgetList<Text>(find.textContaining('Игрок Номер'))
        .map((text) => text.data)
        .toList();
    expect(names, ['Игрок Номер1', 'Игрок Номер2']);
  });

  testWidgets(
    'молчащий об травмах источник объяснён плашкой, а не прочерками',
    (
      tester,
    ) async {
      await _open(tester, _backend());
      await _openSlot(tester, 0);

      // Пустой статус значит «сведений нет», а не «здоров», и сказать об этом
      // обязана витрина: молчание, прочитанное как здоровье, стоит очков тура.
      expect(
        find.textContaining('жарақаттар туралы хабарламайды'),
        findsOneWidget,
      );
    },
  );

  testWidgets('прайс-лист не ответил — шит показывает кеш с плашкой времени', (
    tester,
  ) async {
    // Критерий этапа 6, до недели 8 не проверявшийся ничем.
    //
    // Падает здесь ТОЛЬКО прайс-лист, а не вся сеть, и это не упрощение
    // задачи: при выключенной сети целиком до шита не дойти вовсе — «Моя
    // команда» кеша не имеет (решение kickoff недели 6), и экран фэнтези
    // встаёт на отказе загрузки раньше, чем откроется лист. Проверено
    // рантайм-прогоном этапа 7 и отдельно этим же тестом с `offline = true`;
    // вопрос вынесен заказчику. Здесь проверяется то, за что отвечает сам
    // шит: данные из кеша он показывает и честно помечает их несвежими.
    //
    // Старт холодный: провайдер прайс-листа живёт, пока живёт приложение, и
    // закрытие листа его не роняет — переоткрытие шита отдаёт то, что уже в
    // памяти, и плашке взяться неоткуда.
    final backend = _backend();
    final database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);

    await _open(tester, backend, database: database);
    await _openSlot(tester, 0);
    expect(find.byType(DataAgeBanner), findsNothing);

    await tester.tap(find.byTooltip('Болдырмау'));
    await tester.pumpAndSettle();

    await tester.pumpWidget(const SizedBox.shrink());
    backend.failing.add(_pricesPath);
    await _open(tester, backend, database: database);
    await _openSlot(tester, 0);

    expect(find.byType(DataAgeBanner), findsOneWidget);
    expect(find.text('Игрок Номер1'), findsOneWidget);
  });

  testWidgets('шит верстается на ширине телефона, а не только на холсте', (
    tester,
  ) async {
    // Оба дефекта вёрстки этого этапа были переполнениями, и оба нашлись
    // случайно — на широком холсте их не видно. Тест держит ширину настоящего
    // телефона: переполнение в режиме тестов бросает исключение, поэтому
    // проверка тут — сам факт, что лист построился.
    await _open(
      tester,
      _backend(
        prices: [
          _price(
            1,
            position: 'GK',
            club: 1,
            // Самая длинная строка, какая бывает: все три показателя заполнены,
            // и к ним пометка пропуска тура.
            showcase: const {
              'points': 128,
              'form': [5, null, 8],
              'form_round_numbers': [23, 24, 25],
              'form_average': 6.5,
              'ownership': 99.9,
              'availability': {
                'status': 'suspended',
                'origin': 'derived',
                'note': '',
                'source_status': '',
              },
            },
          ),
        ],
      ),
      canvas: const Size(360, 800),
    );
    await _openSlot(tester, 0);

    expect(find.text('Турды өткізеді'), findsOneWidget);

    // И в развороте: спарклайн с таблицей сезона — самая широкая часть шита.
    await tester.tap(find.byTooltip('Толығырақ'));
    await tester.pumpAndSettle();

    expect(find.text('Турға дайындығы'), findsOneWidget);
  });
}
