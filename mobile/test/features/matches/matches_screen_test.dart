import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/features/matches/widgets/match_card.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

const _configPath = '/api/v1/config/';
const _roundsPath = '/api/v1/matches/rounds/';
const _matchesPath = '/api/v1/matches/';
const _livePath = '/api/v1/matches/live/';

void main() {
  late FakeBackend backend;
  late CacheDatabase database;

  Future<void> pumpMatches(WidgetTester tester) => pumpApp(
        tester,
        // Русский, чтобы проверки читались; поведение от языка не зависит,
        // а полнота казахской локали держится отдельным тестом ARB.
        language: 'ru',
        backend: backend,
        database: database,
      );

  setUp(() {
    backend = FakeBackend({
      _configPath: fixtures.config(),
      _roundsPath: [
        fixtures.round(1),
        fixtures.round(2, isCurrent: true),
      ],
      _matchesPath: fixtures.matchesPage([
        fixtures.match(id: 1, round: 2, home: 'Қайрат', away: 'Астана'),
        fixtures.match(id: 2, round: 2, home: 'Тобыл', away: 'Ақтөбе'),
      ]),
      _livePath: <Map<String, Object?>>[],
    });
    database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);
  });

  group('экран матчей', () {
    testWidgets('открывается на туре, который бэкенд пометил текущим',
        (tester) async {
      // Клиент не выбирает тур сам: у бэкенда окно в три дня вокруг матчей
      // тура, и «первый по номеру» показывал бы март в августе.
      await pumpMatches(tester);

      expect(find.byType(MatchCard), findsNWidgets(2));
      expect(
        backend.requests
            .lastWhere((request) => request.path == _matchesPath)
            .queryParameters['round'],
        2,
      );
    });

    testWidgets('клуб в карточке идёт через рубильник логотипов',
        (tester) async {
      // Тот же долг недели 6, что и у таблицы: карточка рисовала голую
      // монограмму, и рубильник §5.2 на список тура не действовал.
      await pumpMatches(tester);

      expect(find.byType(ClubLogo), findsWidgets);
      expect(find.byType(ClubMonogram), findsWidgets);
    });

    testWidgets('без сети показывает кеш с плашкой времени, а не ошибку',
        (tester) async {
      await pumpMatches(tester);
      expect(find.byType(DataAgeBanner), findsNothing);

      // Холодный старт на той же базе: дерево сносится целиком, состояние
      // провайдеров создаётся заново, а кеш остаётся — так это выглядит
      // после перезапуска приложения. Без сноса Flutter переиспользует
      // элемент ProviderScope, и «перезапуск» ничего бы не проверял.
      await tester.pumpWidget(const SizedBox.shrink());
      backend.offline = true;
      await pumpMatches(tester);

      expect(find.byType(MatchCard), findsNWidgets(2));
      expect(find.byType(DataAgeBanner), findsOneWidget);
      expect(find.textContaining('Данные от'), findsOneWidget);
    });

    testWidgets('без сети и без кеша показывает состояние с повтором',
        (tester) async {
      backend.offline = true;

      await pumpMatches(tester);

      expect(find.byType(MatchCard), findsNothing);
      expect(find.text('Нет соединения'), findsOneWidget);
      expect(find.text('Повторить'), findsOneWidget);
      // Ровно один запрос: Riverpod по умолчанию повторяет любую упавшую
      // загрузку до десяти раз, и всё это время экран остаётся в загрузке —
      // вместо состояния «нет сети» пользователь смотрел бы на спиннер
      // (тот же дефект ловили на этапе 3 у провайдера `/config/`).
      expect(backend.requestsTo(_roundsPath), 1);

      // Сеть вернулась — повтор рисует список, а не требует перезапуска.
      backend.offline = false;
      await tester.tap(find.text('Повторить'));
      await tester.pumpAndSettle();

      expect(find.byType(MatchCard), findsNWidgets(2));
    });

    testWidgets('ошибка бэкенда отличается от отсутствия сети',
        (tester) async {
      // Пользователь по-разному может помочь себе в этих случаях, поэтому и
      // текст разный.
      backend.failing.add(_roundsPath);

      await pumpMatches(tester);

      expect(find.text('Не удалось загрузить данные'), findsOneWidget);
    });

    testWidgets('лента прокручена к текущему туру, а не к первому',
        (tester) async {
      // Регресс на находку живого прогона 2026-08-30: до правки лента
      // строилась ленивым списком, чип двадцать пятого тура не существовал, и
      // `Scrollable.ensureVisible` молча не срабатывал — экран открывался на
      // первом туре, показывая под ним матчи двадцать пятого. Прежние тесты
      // этого не ловили: в них было два тура, оба помещались на экране.
      backend.responses[_roundsPath] = [
        for (var round = 1; round <= 26; round++)
          fixtures.round(round, isCurrent: round == 25),
      ];
      backend.responses[_matchesPath] = fixtures.matchesPage([
        fixtures.match(id: 1, round: 25, home: 'Қайрат', away: 'Астана'),
      ]);

      await pumpMatches(tester);

      // Чип текущего тура существует и стоит в пределах экрана: обе половины
      // важны, потому что ломались они по очереди — сначала не строился сам
      // чип, а построенный мог остаться за правым краем.
      final chip = find.text('25 тур');
      expect(chip, findsOneWidget);
      final left = tester.getTopLeft(chip).dx;
      final right = tester.getBottomRight(chip).dx;
      final width =
          tester.view.physicalSize.width / tester.view.devicePixelRatio;
      expect(left, greaterThanOrEqualTo(0));
      expect(right, lessThanOrEqualTo(width));
    });

    testWidgets('тур без матчей показан с подписью, а не спрятан',
        (tester) async {
      backend.responses[_matchesPath] = fixtures.matchesPage([]);

      await pumpMatches(tester);

      expect(find.byType(MatchCard), findsNothing);
      expect(find.text('Расписание уточняется'), findsOneWidget);
    });

    testWidgets('переключение тура перерисовывает список', (tester) async {
      await pumpMatches(tester);
      backend.responses[_matchesPath] = fixtures.matchesPage([
        fixtures.match(id: 9, round: 1, home: 'Елімай', away: 'Жетісу'),
      ]);

      await tester.tap(find.text('1 тур'));
      await tester.pumpAndSettle();

      expect(find.byType(MatchCard), findsOneWidget);
      expect(find.text('Елімай'), findsOneWidget);
      expect(
        backend.requests
            .lastWhere((request) => request.path == _matchesPath)
            .queryParameters['round'],
        1,
      );
    });

    testWidgets('уже открытый тур рисуется, не дожидаясь медленной сети',
        (tester) async {
      // §3.4: на слабой сети экран показывает кеш, а не спиннер. Проверяется
      // именно это — сеть отвечает, но медленно, и карточки должны быть на
      // экране раньше ответа.
      await pumpMatches(tester);
      backend.responses[_matchesPath] = fixtures.matchesPage([
        fixtures.match(id: 9, round: 1, home: 'Елімай', away: 'Жетісу'),
      ]);
      await tester.tap(find.text('1 тур'));
      await tester.pumpAndSettle();

      backend.delay = const Duration(seconds: 5);
      await tester.tap(find.text('2 тур'));
      // Один кадр на чтение кеша — сеть за это время ответить не успевает.
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));

      expect(find.text('Қайрат'), findsOneWidget);
      expect(find.byType(MatchCard), findsNWidgets(2));

      // Досматриваем отложенный ответ, чтобы за тестом не осталось таймера.
      await tester.pump(const Duration(seconds: 6));
      await tester.pumpAndSettle();
    });

    testWidgets('счёт идущего матча обновляется без действий пользователя',
        (tester) async {
      backend.responses[_matchesPath] = fixtures.matchesPage([
        fixtures.match(id: 1, round: 2, home: 'Қайрат', away: 'Астана'),
        fixtures.match(
          id: 2,
          round: 2,
          home: 'Тобыл',
          away: 'Ақтөбе',
          status: 'live',
          isLive: true,
          minute: 12,
          homeScore: 0,
          awayScore: 0,
        ),
      ]);
      backend.sequences[_livePath] = [
        <Map<String, Object?>>[],
        [
          fixtures.match(
            id: 2,
            round: 2,
            home: 'Тобыл',
            away: 'Ақтөбе',
            status: 'live',
            isLive: true,
            minute: 63,
            homeScore: 1,
            awayScore: 0,
          ),
        ],
      ];

      await pumpMatches(tester);

      // Идущий матч закреплён сверху (§2.1).
      final cards = tester.widgetList<MatchCard>(find.byType(MatchCard));
      expect(cards.first.match.id, 2);
      expect(find.text('12′'), findsOneWidget);

      // Полминуты спустя счёт другой, и пользователь для этого ничего не
      // делал.
      await tester.pump(const Duration(seconds: 31));
      await tester.pumpAndSettle();

      expect(find.text('63′'), findsOneWidget);
      expect(backend.requestsTo(_livePath), greaterThan(1));
    });

    testWidgets('переключение тура не даёт лишнего опроса живого счёта',
        (tester) async {
      // Список матчей на кадр уходит в загрузку, и если живой счёт читать
      // внутри него, провайдер теряет единственного подписчика,
      // уничтожается и тут же создаётся заново — это запрос вне такта
      // (находка devtools-verify на живой сборке).
      await pumpMatches(tester);
      final pollsBefore = backend.requestsTo(_livePath);

      await tester.tap(find.text('1 тур'));
      await tester.pumpAndSettle();

      expect(backend.requestsTo(_livePath), pollsBefore);
    });

    testWidgets('на соседней вкладке живой счёт не опрашивается',
        (tester) async {
      // Вкладки живут в IndexedStack: экран матчей остаётся в дереве, и без
      // проверки видимости опрос шёл бы с экрана таблицы.
      await pumpMatches(tester);
      final pollsOnMatches = backend.requestsTo(_livePath);

      await tester.tap(find.byIcon(Icons.leaderboard_outlined));
      await tester.pumpAndSettle();
      await tester.pump(const Duration(seconds: 31));
      await tester.pumpAndSettle();

      expect(backend.requestsTo(_livePath), pollsOnMatches);
    });
  });
}
