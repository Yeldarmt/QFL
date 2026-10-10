import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/features/standings/widgets/form_badges.dart';
import 'package:qfl/features/standings/widgets/standings_table.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

const _configPath = '/api/v1/config/';
const _standingsPath = '/api/v1/standings/';
const _roundsPath = '/api/v1/matches/rounds/';
const _teamPath = '/api/v1/teams/4/';
const _squadPath = '/api/v1/teams/4/squad/';

/// Цвет зоны Лиги чемпионов из `/config/` — им проверяется, что таблица
/// красится по справочнику, а не по коду из строки.
const _championsLeagueColor = Color(0xFF1B7F5A);

void main() {
  late FakeBackend backend;
  late CacheDatabase database;

  Future<void> pumpStandings(WidgetTester tester) async {
    await pumpApp(
      tester,
      language: 'ru',
      backend: backend,
      database: database,
    );
    await tester.tap(find.text('Таблица'));
    await tester.pumpAndSettle();
  }

  setUp(() {
    backend = FakeBackend({
      _configPath: fixtures.config(
        zones: [
          fixtures.standingZone(
            code: 'champion',
            name: 'Чемпион',
            color: '#0B7A3B',
            from: 1,
            to: 1,
          ),
          fixtures.standingZone(
            code: 'champions_league',
            name: 'Лига чемпионов',
            color: '#1B7F5A',
            from: 2,
            to: 2,
          ),
        ],
      ),
      _roundsPath: [fixtures.round(1, isCurrent: true)],
      _standingsPath: [
        fixtures.standing(position: 1, teamId: 1, teamName: 'Ордабасы'),
        // Строка отдаёт код, которого в справочнике зон нет вовсе — ровно как
        // на живых данных.
        fixtures.standing(
          position: 2,
          teamId: 4,
          teamName: 'Қайрат',
          zone: 'euro_cups',
          form: 'WWWWW',
          // Клуб поднялся на две строки: так проверяется знак изменения места.
          // У остальных строк источник его не прислал — на живых данных поле
          // пустое у части клубов.
          positionChange: 2,
        ),
        fixtures.standing(position: 3, teamId: 2, teamName: 'Астана'),
      ],
      _teamPath: fixtures.fullTeam(
        4,
        'Қайрат',
        city: 'Алматы',
        foundedYear: 1954,
      ),
      _squadPath: [
        fixtures.player(id: 7, name: 'Сағадат Тұрсынбай', teamId: 4),
      ],
    });
    database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);
  });

  group('экран таблицы', () {
    testWidgets('строки идут в порядке, который прислал бэкенд',
        (tester) async {
      await pumpStandings(tester);

      expect(find.byType(StandingsTable), findsOneWidget);
      final positions = tester
          .widgetList<Text>(find.descendant(
            of: find.byType(StandingsTable),
            matching: find.byType(Text),
          ))
          .map((text) => text.data)
          .toList();
      expect(
        positions.indexOf('Ордабасы') < positions.indexOf('Қайрат'),
        isTrue,
      );
      expect(find.text('Астана'), findsOneWidget);
    });

    testWidgets('изменение места читается не только цветом', (tester) async {
      // Экран принят на неделе 3, но знак изменения места тестами покрыт не
      // был — а на этапе 7 недели 6 он стал общим с таблицей лиги
      // (`core/widgets/place_change.dart`) и заодно получил подпись
      // направления, которой здесь не было: до этого направление несла
      // только разница цветов, невидимая при дальтонизме.
      final semantics = tester.ensureSemantics();
      await pumpStandings(tester);

      expect(
        find.descendant(
          of: find.byType(StandingsTable),
          matching: find.byIcon(Icons.arrow_drop_up),
        ),
        findsOneWidget,
      );
      expect(
        tester.getSemantics(find.byIcon(Icons.arrow_drop_up)).label,
        'поднялась на 2 места',
      );
      // Остальные строки изменения не прислали: пустота, а не стрелка вниз и
      // не ноль — «менять было не с чем» и «место не изменилось» это разные
      // состояния.
      expect(find.byIcon(Icons.arrow_drop_down), findsNothing);
      semantics.dispose();
    });

    testWidgets('зона красится по месту, а не по коду из строки',
        (tester) async {
      // Второе место в справочнике — Лига чемпионов, а строка отдаёт
      // `euro_cups`, которого в справочнике нет: по коду место осталось бы
      // без цвета.
      await pumpStandings(tester);

      expect(
        find.byWidgetPredicate(
          (widget) =>
              widget is Container && widget.color == _championsLeagueColor,
        ),
        findsOneWidget,
      );
    });

    testWidgets('легенда зон стоит после 16-й строки и едет с прокруткой',
        (tester) async {
      // AC-6b.1: закреплённая под таблицей легенда читалась концом таблицы и
      // отнимала у неё высоту; теперь это последний элемент той же прокрутки.
      backend.responses[_standingsPath] = [
        for (var i = 1; i <= 16; i++)
          fixtures.standing(
            position: i,
            teamId: 100 + i,
            teamName: 'Клуб $i',
          ),
      ];
      tester.view.physicalSize = const Size(360, 640);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await pumpStandings(tester);

      final legend = find.text('Чемпион');
      final lastRow = find.text('Клуб 16');
      expect(legend, findsOneWidget);
      expect(lastRow, findsOneWidget);
      // Ниже последней строки, а не рядом с ней у нижнего края экрана: на
      // 640 точках 16 строк по 48 не помещаются, и закреплённая легенда была
      // бы в кадре сразу.
      expect(
        tester.getTopLeft(legend).dy,
        greaterThan(tester.getBottomLeft(lastRow).dy),
      );
      expect(tester.getTopLeft(legend).dy, greaterThan(640));

      await tester.drag(
        find.byType(StandingsTable),
        const Offset(0, -1000),
      );
      await tester.pumpAndSettle();
      expect(tester.getTopLeft(legend).dy, lessThan(640));
    });

    testWidgets('заголовок «Клуб» не прижат к краю экрана', (tester) async {
      await pumpStandings(tester);

      expect(
        tester.getTopLeft(find.text('Клуб')).dx,
        greaterThanOrEqualTo(AppSpacing.lg),
      );
    });

    testWidgets('подписи зон приходят из конфига, а не из кода',
        (tester) async {
      await pumpStandings(tester);

      expect(find.text('Лига чемпионов'), findsOneWidget);
      expect(find.text('Чемпион'), findsOneWidget);
    });

    testWidgets('клуб в строке идёт через рубильник логотипов',
        (tester) async {
      // Структурная проверка, а не косметика: до недели 7 таблица рисовала
      // голую `ClubMonogram`, и рубильник `club_logos_enabled` (§5.2) на неё
      // не действовал вовсе — выключить логотипы перед публикацией в сторах
      // означало бы выключить их всюду, кроме этого экрана. Что сам `ClubLogo`
      // рубильник соблюдает, держит `test/core/widgets/club_logo_test.dart`.
      await pumpStandings(tester);

      expect(find.byType(ClubLogo), findsWidgets);
      expect(find.byType(ClubMonogram), findsWidgets);
    });

    testWidgets('форма последних матчей показана бейджами', (tester) async {
      await pumpStandings(tester);

      expect(find.byType(FormBadges), findsNWidgets(3));
      // Пять матчей формы — пять букв.
      expect(find.text('W'), findsWidgets);
    });

    testWidgets('тап по строке открывает клуб', (tester) async {
      await pumpStandings(tester);

      await tester.tap(find.text('Қайрат'));
      await tester.pumpAndSettle();

      // Заголовок экрана клуба — название самого клуба, а не слово «Клуб»,
      // и состав того клуба, по которому нажали.
      expect(find.text('Қайрат'), findsWidgets);
      expect(find.text('Сағадат Тұрсынбай'), findsOneWidget);
    });

    testWidgets('без сети таблица показана из кеша с плашкой времени',
        (tester) async {
      await pumpStandings(tester);
      expect(find.byType(DataAgeBanner), findsNothing);

      // Холодный старт на той же базе — как после перезапуска приложения.
      await tester.pumpWidget(const SizedBox.shrink());
      backend.offline = true;
      await pumpStandings(tester);

      expect(find.byType(StandingsTable), findsOneWidget);
      expect(find.byType(DataAgeBanner), findsOneWidget);
      expect(find.textContaining('Данные от'), findsOneWidget);
    });

    testWidgets('без сети и без кеша показано состояние с повтором',
        (tester) async {
      backend.offline = true;

      await pumpStandings(tester);

      expect(find.byType(StandingsTable), findsNothing);
      expect(find.text('Нет соединения'), findsOneWidget);
      expect(find.text('Повторить'), findsOneWidget);
      expect(backend.requestsTo(_standingsPath), 1);
    });
  });
}
