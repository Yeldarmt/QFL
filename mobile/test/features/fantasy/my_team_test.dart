import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/features/fantasy/widgets/assembly_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/features/fantasy/widgets/team_header.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fantasy_nav.dart';
import '../../support/fixtures.dart';

const _myTeamPath = '/api/v1/fantasy/my-team/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

/// Отказ валидатора DRF по полю `name` — готовым текстом, без доменного кода.
const _tooLong = 'Убедитесь, что это значение содержит не более 64 символов.';

/// Момент, от которого отсчитываются все дедлайны в этом файле.
final _now = DateTime.utc(2026, 9, 1, 12);

/// Игрок состава в форме ответа бэкенда.
Map<String, Object?> _player(
  int id, {
  required String position,
  bool starter = true,
  int? benchOrder,
  bool captain = false,
  bool viceCaptain = false,
  Map<String, Object?>? club,
}) => squadRow(
  id,
  position: position,
  starter: starter,
  club: club,
  benchOrder: benchOrder,
  captain: captain,
  viceCaptain: viceCaptain,
  firstName: 'Игрок',
  lastName: 'Номер',
);

/// Ответ `GET /my-team/`.
Map<String, Object?> _myTeam({
  DateTime? deadline,
  List<Map<String, Object?>>? squad,
  bool inherited = false,
  bool withRound = true,
  String budgetLeft = '12.5',
  int? freeTransfers = 1,
  List<Map<String, Object?>> fixtures = const [],
}) => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': budgetLeft,
  'chips_used': <String, int>{},
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': withRound
      ? fantasyRound(
          deadlineAt: (deadline ?? _now.add(const Duration(days: 3, hours: 4)))
              .toIso8601String(),
          status: 'upcoming',
          fixtures: fixtures,
        )
      : null,
  'squad': squad == null ? null : {'rows': squad, 'is_inherited': inherited},
  'free_transfers': withRound ? freeTransfers : null,
  'chip': null,
};

/// Открывает «Мою команду» тем же путём, что и пользователь: таб → дом →
/// кнопка состава (корень таба — дом, гейт 1 недели 11).
Future<void> _openFantasy(WidgetTester tester) => openMyTeam(tester);

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  DateTime Function()? now,
  CacheDatabase? database,
  FakeAnalytics? analytics,
}) async {
  await pumpApp(
    tester,
    backend: backend,
    tokens: _tokens,
    now: now ?? () => _now,
    database: database,
    analytics: analytics,
  );
  await _openFantasy(tester);
}

void main() {
  testWidgets('команды ещё нет — предлагается завести её именем', (
    tester,
  ) async {
    // Бэкенд отвечает на это 404 с кодом `team_not_found`, и показать здесь
    // «не найдено» значило бы объявить сбоем состояние, с которого начинают
    // все.
    final backend = FakeBackend({_myTeamPath: refusal('team_not_found')})
      ..statuses[_myTeamPath] = [404];

    await _open(tester, backend);

    expect(find.text('Командаңызды құрыңыз'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Команда құру'), findsOneWidget);
    expect(find.text('Бірдеңе дұрыс болмады. Қайталап көріңіз'), findsNothing);
  });

  testWidgets('пустое имя команду не заводит и запроса не шлёт', (
    tester,
  ) async {
    final backend = FakeBackend({_myTeamPath: refusal('team_not_found')})
      ..statuses[_myTeamPath] = [404];
    await _open(tester, backend);
    final before = backend.requestsTo(_myTeamPath);

    await tester.tap(find.widgetWithText(FilledButton, 'Команда құру'));
    await tester.pumpAndSettle();

    expect(find.text('Атауын енгізіңіз'), findsOneWidget);
    expect(backend.requestsTo(_myTeamPath), before);
  });

  testWidgets('после заведения команды показывается поле, а не форма', (
    tester,
  ) async {
    final backend = FakeBackend({_myTeamPath: refusal('team_not_found')})
      ..statuses[_myTeamPath] = [404, 201]
      ..sequences[_myTeamPath] = [refusal('team_not_found'), _myTeam()];

    final analytics = FakeAnalytics();
    await _open(tester, backend, analytics: analytics);
    await tester.enterText(find.byType(TextField), 'Менің командам');
    await tester.tap(find.widgetWithText(FilledButton, 'Команда құру'));
    await tester.pumpAndSettle();

    // Имя команды ищется в шапке, а не по всему экрану: с недели 11 у «Моей
    // команды» тот же заголовок, и просто `find.text` нашёл бы оба.
    expect(
      find.descendant(
        of: find.byType(TeamHeader),
        matching: find.text('Менің командам'),
      ),
      findsOneWidget,
    );
    // §9: с этого события начинается ступень воронки «собран состав» — та
    // самая, на которой она чаще всего и проваливается. Разница между ним и
    // `squad_saved` — ровно те, кто не довёл сборку пятнадцати до конца.
    expect(analytics.countOf('squad_created'), 1);
    // Заведённая команда сразу зовёт собирать состав: пустое поле — это не
    // пустое состояние, а первый шаг (§10 DoD «до собранного состава»).
    expect(find.text('Құрам жинау'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Команда құру'), findsNothing);
  });

  testWidgets('занятое имя показывается подписью кода, а не общей ошибкой', (
    tester,
  ) async {
    final backend = FakeBackend({_myTeamPath: refusal('team_not_found')})
      ..statuses[_myTeamPath] = [404, 400]
      ..sequences[_myTeamPath] = [
        refusal('team_not_found'),
        refusal('team_exists'),
      ];

    await _open(tester, backend);
    await tester.enterText(find.byType(TextField), 'Менің командам');
    await tester.tap(find.widgetWithText(FilledButton, 'Команда құру'));
    await tester.pumpAndSettle();

    expect(find.text('Бұл серияда команда бұрын құрылған'), findsOneWidget);
    // Форма остаётся открытой вместе с набранным именем: `AsyncError` подменил
    // бы весь экран и стёр введённое.
    expect(find.widgetWithText(FilledButton, 'Команда құру'), findsOneWidget);
  });

  testWidgets('отказ по полю показывается текстом сервера', (tester) async {
    // `TeamNameSerializer` — обычный `ModelSerializer`, и его валидатор длины
    // приезжает БЕЗ доменного кода, конвертом `fields`. Через подписи кодов
    // такой отказ схлопывался бы в «что-то пошло не так», хотя сервер прислал
    // объяснение (докстрока `ApiDomainError.fields` требует показать его).
    final backend = FakeBackend({_myTeamPath: refusal('team_not_found')})
      ..statuses[_myTeamPath] = [404, 400]
      ..sequences[_myTeamPath] = [
        refusal('team_not_found'),
        {
          'code': 'invalid',
          'detail': 'Ошибка валидации.',
          'fields': {
            'name': [_tooLong],
          },
        },
      ];

    await _open(tester, backend);
    await tester.enterText(find.byType(TextField), 'а' * 65);
    await tester.tap(find.widgetWithText(FilledButton, 'Команда құру'));
    await tester.pumpAndSettle();

    expect(find.text(_tooLong), findsOneWidget);
    expect(find.text('Команда құрылмады. Қайталап көріңіз'), findsNothing);
  });

  testWidgets('жест обновления перечитывает команду с сервера', (tester) async {
    // Кеша у «моей команды» нет по решению kickoff, поэтому «потянуть вниз» —
    // единственный способ забрать сдвинутый дедлайн или унаследованный состав.
    // Пустой состав помещается в экран целиком: без физики
    // `AlwaysScrollableScrollPhysics` жест не дошёл бы до `RefreshIndicator`.
    final backend = FakeBackend({_myTeamPath: _myTeam()});
    await _open(tester, backend);
    final before = backend.requestsTo(_myTeamPath);

    await tester.fling(find.byType(AssemblyField), const Offset(0, 300), 1000);
    await tester.pumpAndSettle();

    expect(backend.requestsTo(_myTeamPath), before + 1);
  });

  testWidgets('открытого тура нет — экран это объясняет, а не пустеет', (
    tester,
  ) async {
    // Серия — с туром, дедлайн которого ещё впереди: сыгранного тура нет, и
    // показывать замороженное поле нечего (этап 6a). Без серии экран честно
    // показал бы отказ загрузки, а не «тура нет».
    await _open(
      tester,
      FakeBackend({
        _myTeamPath: _myTeam(withRound: false),
        '/api/v1/fantasy/series/current/': fantasySeries(
          rounds: [
            fantasyRound(
              deadlineAt: '2026-09-04T12:00:00.000Z',
              status: 'upcoming',
            ),
          ],
        ),
      }),
    );

    expect(find.text('Ашық тур жоқ'), findsOneWidget);
    expect(find.byType(SquadField), findsNothing);
    // Трансферов без тура нет вовсе — ноль соврал бы, что их израсходовали.
    expect(find.text('Тегін трансфер'), findsNothing);
    expect(find.text('Бюджет'), findsOneWidget);
  });

  testWidgets('состав не собран — поле зовёт его собрать', (tester) async {
    await _open(tester, FakeBackend({_myTeamPath: _myTeam()}));

    expect(find.text('Құрам жинау'), findsOneWidget);
    expect(find.text('0/15'), findsOneWidget);
    expect(find.text('Бос орынды түртіп, ойыншы таңдаңыз.'), findsOneWidget);
    // Пятнадцать пустых мест по составу §4.1, а не по стартовой схеме.
    expect(find.byType(SquadSlot), findsNWidgets(15));
  });

  testWidgets('унаследованный состав виден до первой правки', (tester) async {
    await _open(
      tester,
      FakeBackend({
        _myTeamPath: _myTeam(
          squad: [
            _player(1, position: 'GK'),
            _player(2, position: 'DEF', captain: true),
          ],
          inherited: true,
        ),
      }),
    );

    expect(
      find.text(
        'Құрам өткен турдан алынды. Өзгертпесеңіз, осы күйінде қалады.',
      ),
      findsOneWidget,
    );
    expect(find.text('Номер2'), findsOneWidget);
    expect(find.text('К'), findsOneWidget);
    expect(find.text('2/15'), findsOneWidget);
  });

  testWidgets('соперник тура доезжает до карточки через справочник клубов', (
    tester,
  ) async {
    // Сквозная проверка проводки этапа 3: тур отдаёт ПАРЫ идентификаторов,
    // названия лежат в справочнике, и соединяет их клиент. Виджет-тесты
    // соединения не проверяют — им соперник приходит уже разобранным.
    await _open(
      tester,
      FakeBackend({
        _myTeamPath: _myTeam(
          squad: [
            _player(1, position: 'GK', club: team(1, 'Қайрат')),
          ],
          fixtures: [roundFixture(id: 1, home: 2, away: 1)],
        ),
        '/api/v1/teams/': [team(2, 'Астана', shortName: 'АСТ')],
      }),
    );

    expect(find.text('АСТ (Қ)'), findsOneWidget);
  });

  testWidgets('до дедлайна больше суток — отсчёт в днях и часах', (
    tester,
  ) async {
    await _open(
      tester,
      FakeBackend({
        _myTeamPath: _myTeam(
          deadline: _now.add(const Duration(days: 3, hours: 4, minutes: 30)),
        ),
      }),
    );

    expect(find.text('Дедлайнға дейін'), findsOneWidget);
    expect(find.text('3 күн 4 сағ'), findsOneWidget);
  });

  testWidgets('меньше часа — отсчёт в минутах и секундах и тикает', (
    tester,
  ) async {
    // Часы подменены: `tester.pump` двигает таймеры, но не настенное время, и
    // без подмены отсчёт в тесте не сдвинулся бы никогда.
    var now = _now;
    await _open(
      tester,
      FakeBackend({
        _myTeamPath: _myTeam(deadline: _now.add(const Duration(minutes: 5))),
      }),
      now: () => now,
    );

    expect(find.text('5 мин 0 с'), findsOneWidget);

    now = _now.add(const Duration(minutes: 1, seconds: 10));
    await tester.pump(const Duration(seconds: 1));

    expect(find.text('3 мин 50 с'), findsOneWidget);
  });

  testWidgets(
    'дедлайн прошёл при открытом экране — режим чтения без перезагрузки',
    (
      tester,
    ) async {
      var now = _now;
      final backend = FakeBackend({
        _myTeamPath: _myTeam(
          deadline: _now.add(const Duration(seconds: 30)),
          squad: [_player(1, position: 'GK')],
          inherited: true,
        ),
      });
      await _open(tester, backend, now: () => now);

      expect(find.text('Тур жабылды'), findsNothing);
      final requests = backend.requestsTo(_myTeamPath);

      now = _now.add(const Duration(minutes: 1));
      await tester.pump(const Duration(seconds: 1));
      // Второй кадр: о закрытии тура отсчёт сообщает экрану ПОСЛЕ кадра, а не
      // внутри него, — иначе дедлайн, приехавший с сервера уже прошедшим,
      // ронял бы «Мою команду» целиком (`DeadlineCountdown._notifyExpired`).
      await tester.pump();

      // Замок вытесняет плашку наследования: «если не менять, останется так»
      // после дедлайна — уже неправда.
      expect(find.text('Тур жабылды'), findsNWidgets(2));
      expect(
        find.text(
          'Құрам өткен турдан алынды. Өзгертпесеңіз, осы күйінде қалады.',
        ),
        findsNothing,
      );
      // Экран не ходил за этим на сервер: момент известен и так, а на слабой
      // сети запрос замер бы с открытым туром ровно тогда, когда он уже закрыт.
      expect(backend.requestsTo(_myTeamPath), requests);
    },
  );

  testWidgets('экран, открытый после дедлайна, закрыт с первого кадра', (
    tester,
  ) async {
    // Перехода здесь нет вовсе, и полагаться на отсчёт нельзя: начальное
    // состояние берётся у часов.
    await _open(
      tester,
      FakeBackend({
        _myTeamPath: _myTeam(
          deadline: _now.subtract(const Duration(hours: 2)),
          squad: [_player(1, position: 'GK')],
          inherited: true,
        ),
      }),
    );

    expect(find.text('Тур жабылды'), findsNWidgets(2));
  });

  testWidgets('серия ещё не началась — показана причина, а не «нет сети»', (
    tester,
  ) async {
    final backend = FakeBackend({_myTeamPath: refusal('series_not_started')})
      ..statuses[_myTeamPath] = [404];

    await _open(tester, backend);

    expect(find.text('Серия әлі басталған жоқ'), findsOneWidget);
  });

  testWidgets('без сети состав из кеша не показывается', (tester) async {
    // Решение kickoff этапа 4: состав — состояние, которое пользователь сам
    // меняет, и плашка «данные от HH:MM» над ним означала бы правку поверх
    // устаревшего с молчаливым затиранием чужой.
    //
    // База кеша **одна на оба запуска** — иначе тест не проверял бы ничего:
    // на чистой базе показывать было бы нечего и у экрана, который кеширует.
    driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
    final database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);

    final backend = FakeBackend({_myTeamPath: _myTeam()});
    await _open(tester, backend, database: database);
    expect(
      find.descendant(
        of: find.byType(TeamHeader),
        matching: find.text('Менің командам'),
      ),
      findsOneWidget,
    );

    backend.offline = true;
    await tester.pumpWidget(const SizedBox.shrink());
    await _open(tester, backend, database: database);

    expect(find.text('Байланыс жоқ'), findsOneWidget);
    expect(find.byType(TeamHeader), findsNothing);
    expect(find.textContaining('Деректер'), findsNothing);
  });
}
