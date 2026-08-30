import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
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

void main() {
  late FakeBackend backend;
  late CacheDatabase database;

  /// Открывает список клубов: таб «Таблица», сегмент «Клубы».
  Future<void> pumpClubs(WidgetTester tester) async {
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
  }

  Future<void> pumpTeam(WidgetTester tester) async {
    await pumpClubs(tester);
    await tester.tap(find.text('Қайрат'));
    await tester.pumpAndSettle();
  }

  setUp(() {
    backend = FakeBackend({
      _configPath: fixtures.config(),
      _roundsPath: <Object?>[],
      _standingsPath: <Object?>[],
      // Порядок задаёт бэкенд коллацией языка запроса: «Каспий» перед
      // «Қайрат» — это казахский алфавит, а не сортировка клиента.
      _teamsPath: [
        fixtures.fullTeam(1, 'Астана'),
        fixtures.fullTeam(9, 'Каспий'),
        fixtures.fullTeam(4, 'Қайрат', city: 'Алматы', foundedYear: 1954),
      ],
      _teamPath: fixtures.fullTeam(
        4,
        'Қайрат',
        city: 'Алматы',
        foundedYear: 1954,
      ),
      _squadPath: [
        fixtures.player(
          id: 1,
          name: 'Темірлан Анарбеков',
          position: 'GK',
          jerseyNumber: 1,
        ),
        fixtures.player(
          id: 2,
          name: 'Луис Мата',
          position: 'DEF',
          jerseyNumber: 3,
          countryCode: 'PT',
          countryName: 'Португалия',
          isLegionnaire: true,
        ),
        fixtures.player(id: 3, name: 'Дастан Сатпаев', position: 'FWD'),
      ],
    });
    database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);
  });

  group('список клубов', () {
    testWidgets('порядок бэкенда сохраняется, клиент не пересортировывает',
        (tester) async {
      await pumpClubs(tester);

      // Клиент обязан рисовать ответ как есть: `String.compareTo` в Dart
      // сравнивает кодовые точки, и казахская К перед Қ так не получится —
      // сортировка живёт в коллации Postgres (`catalog/0003`).
      final names = tester
          .widgetList<ListTile>(find.byType(ListTile))
          .map((tile) => (tile.title! as Text).data)
          .toList();
      expect(names, ['Астана', 'Каспий', 'Қайрат']);
    });

    testWidgets('тап открывает клуб', (tester) async {
      await pumpTeam(tester);

      // Подпись и значение — раздельные строки, а не склейка через двоеточие:
      // пунктуация в `'$label: $value'` проходила бы мимо ARB.
      expect(find.text('Город'), findsOneWidget);
      expect(find.text('Алматы'), findsOneWidget);
      expect(find.text('Год основания'), findsOneWidget);
      expect(find.text('1954'), findsOneWidget);
    });
  });

  group('карточка клуба', () {
    testWidgets('состав сгруппирован по амплуа в футбольном порядке',
        (tester) async {
      await pumpTeam(tester);

      // Бэкенд отдаёт состав по алфавиту кодов (DEF, FWD, GK, MID) — читать
      // его так невозможно, поэтому порядок задаёт клиент.
      final headers = ['Вратарь', 'Защитник', 'Нападающий'];
      final positions = headers
          .map((header) => tester.getTopLeft(find.text(header)).dy)
          .toList();
      expect(positions, orderedEquals([...positions]..sort()));
    });

    testWidgets('легионер помечен прямо в составе', (tester) async {
      await pumpTeam(tester);

      // Признак стоит у одного игрока из трёх — того, у кого гражданство не
      // казахстанское (§3.3).
      expect(find.byIcon(Icons.flight_takeoff), findsOneWidget);
    });

    testWidgets('пустых полей клуба на экране нет', (tester) async {
      backend.responses[_teamPath] = fixtures.fullTeam(4, 'Қайрат');
      await pumpTeam(tester);

      // Ни города, ни года основания источник не дал — блоков нет вовсе,
      // прочерки не рисуются: пустая строка честнее выдуманной.
      expect(find.textContaining('Город'), findsNothing);
      expect(find.textContaining('Год основания'), findsNothing);
    });

    testWidgets('показ включён, но ссылки нет — монограмма', (tester) async {
      backend.responses[_configPath] = fixtures.config(clubLogosEnabled: true);
      await pumpTeam(tester);

      expect(find.byType(ClubMonogram), findsWidgets);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('флаг выключает логотипы, даже если ссылка пришла',
        (tester) async {
      backend.responses[_teamPath] = fixtures.fullTeam(
        4,
        'Қайрат',
        logoUrl: 'https://example.org/logo.png',
      );
      await pumpTeam(tester);

      // Рубильник §5.2 гасит показ на клиенте, не полагаясь на то, что
      // бэкенд уже убрал ссылку из ответа.
      expect(find.byType(ClubMonogram), findsWidgets);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('показ включён и ссылка есть — грузится логотип',
        (tester) async {
      backend.responses[_configPath] = fixtures.config(clubLogosEnabled: true);
      backend.responses[_teamPath] = fixtures.fullTeam(
        4,
        'Қайрат',
        logoUrl: 'https://example.org/logo.png',
      );
      await pumpTeam(tester);

      // Картинка в тесте не загрузится (сети нет), и на её месте окажется
      // монограмма — важно, что приложение вообще пошло за логотипом.
      expect(find.byType(Image), findsWidgets);
    });

    testWidgets('без сети клуб открывается из кеша с плашкой времени',
        (tester) async {
      await pumpTeam(tester);
      expect(find.byType(DataAgeBanner), findsNothing);

      // Холодный старт на той же базе — как после перезапуска в офлайне.
      await tester.pumpWidget(const SizedBox.shrink());
      backend.offline = true;
      await pumpTeam(tester);

      expect(find.byType(DataAgeBanner), findsOneWidget);
      expect(find.text('Темірлан Анарбеков'), findsOneWidget);
    });
  });
}
