import 'package:drift/native.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/cache/cache_database.dart';
import 'package:qfl/core/time/live_polling.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/external_link_button.dart';
import 'package:qfl/features/matches/matches_providers.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

const _configPath = '/api/v1/config/';
const _roundsPath = '/api/v1/matches/rounds/';
const _matchesPath = '/api/v1/matches/';
const _livePath = '/api/v1/matches/live/';
const _matchPath = '/api/v1/matches/77/';

const _homeId = 1;
const _awayId = 2;

void main() {
  late FakeBackend backend;
  late CacheDatabase database;

  List<Map<String, Object?>> squadOf(int teamId, {required int firstId}) => [
        fixtures.lineupSlot(
          id: firstId,
          teamId: teamId,
          playerId: firstId,
          isStarter: true,
          position: 'GK',
          jerseyNumber: 1,
          isCaptain: true,
        ),
        fixtures.lineupSlot(
          id: firstId + 1,
          teamId: teamId,
          playerId: firstId + 1,
          isStarter: true,
          position: 'FWD',
          jerseyNumber: 9,
        ),
        fixtures.lineupSlot(
          id: firstId + 2,
          teamId: teamId,
          playerId: firstId + 2,
          isStarter: false,
          jerseyNumber: 17,
        ),
      ];

  /// Сыгранный матч: гол с ассистентом, карточка и замена.
  Map<String, Object?> playedMatch({
    bool isLive = false,
    String? status,
    int? minute,
    int homeScore = 1,
    int awayScore = 0,
    bool voidedGoal = false,
    String ticketUrl = '',
    String protocolUrl = '',
  }) =>
      fixtures.matchDetail(
        id: 77,
        status: status ?? (isLive ? 'live' : 'finished'),
        isLive: isLive,
        minute: minute,
        homeScore: homeScore,
        awayScore: awayScore,
        ticketUrl: ticketUrl,
        protocolUrl: protocolUrl,
        players: [
          fixtures.matchPlayer(id: 1, name: 'Темірлан Анарбеков',
              position: 'GK'),
          fixtures.matchPlayer(id: 2, name: 'Дастан Сатпаев',
              position: 'FWD'),
          fixtures.matchPlayer(id: 3, name: 'Ерсін Тұңғышбаев'),
          fixtures.matchPlayer(id: 11, name: 'Владимир Стойкович',
              position: 'GK'),
          fixtures.matchPlayer(id: 12, name: 'Асхат Тағыберген',
              position: 'FWD'),
          fixtures.matchPlayer(id: 13, name: 'Данил Устименко'),
        ],
        lineups: [
          ...squadOf(_homeId, firstId: 1),
          ...squadOf(_awayId, firstId: 11),
        ],
        events: [
          fixtures.matchEvent(
            id: 1,
            type: 'goal',
            minute: 16,
            teamId: _homeId,
            playerId: 2,
            assistPlayerId: 3,
            relatedPlayerId: 11,
            isVoided: voidedGoal,
          ),
          fixtures.matchEvent(
            id: 2,
            type: 'yellow_card',
            minute: 27,
            teamId: _awayId,
            playerId: 13,
          ),
          fixtures.matchEvent(
            id: 3,
            type: 'substitution',
            minute: 63,
            teamId: _homeId,
            playerId: 2,
            relatedPlayerId: 3,
            half: 2,
          ),
        ],
      );

  Future<void> openMatch(WidgetTester tester) async {
    // Экран матча длиннее телефона: шапка, факты, сводка, лента событий и два
    // состава. На стандартной тестовой поверхности 800×600 нижняя половина
    // просто не строится — `ListView` её не создаёт, — и проверка «состав
    // виден» проверяла бы виртуализацию списка, а не экран. Поверхность
    // растягивается по высоте, чтобы кадр содержал экран целиком.
    tester.view.physicalSize = const Size(1200, 4000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await pumpApp(
      tester,
      language: 'ru',
      backend: backend,
      database: database,
    );
    await tester.tap(find.text('Оқжетпес'));
    await tester.pumpAndSettle();
  }

  setUp(() {
    backend = FakeBackend({
      _configPath: fixtures.config(),
      _roundsPath: [fixtures.round(2, isCurrent: true)],
      _matchesPath: fixtures.matchesPage([
        fixtures.match(id: 77, round: 2, status: 'finished'),
      ]),
      _livePath: <Object?>[],
      _matchPath: playedMatch(),
    });
    database = CacheDatabase(NativeDatabase.memory());
    addTearDown(database.close);
  });

  group('переход на матч', () {
    testWidgets('тап по карточке открывает экран матча', (tester) async {
      await openMatch(tester);

      // Заголовок — тур: имена команд стоят в шапке под ним, а склейка
      // «клуб — клуб» в заголовке была бы текстом мимо ARB.
      expect(find.text('2 тур'), findsOneWidget);
      expect(find.text('Судья'), findsOneWidget);
      expect(find.text('Данияр Сахи'), findsOneWidget);
    });
  });

  group('шапка матча', () {
    testWidgets('клуб в шапке идёт через рубильник логотипов', (tester) async {
      // Третий из трёх экранов недели 3, обходивших рубильник §5.2 голой
      // монограммой. Здесь логотип крупный — на нём выключение флага заметнее
      // всего.
      await openMatch(tester);

      expect(find.byType(ClubLogo), findsWidgets);
      expect(find.byType(ClubMonogram), findsWidgets);
    });
  });

  group('таймлайн', () {
    testWidgets('события подписаны именами и минутами', (tester) async {
      await openMatch(tester);

      expect(find.text('16′'), findsOneWidget);
      expect(find.text('Дастан Сатпаев'), findsWidgets);
      // Ассистент — отдельной строкой под автором гола.
      expect(find.text('Пас: Ерсін Тұңғышбаев'), findsOneWidget);
      expect(find.text('Жёлтая карточка'), findsOneWidget);
    });

    testWidgets('отменённое VAR событие помечено, а не удалено',
        (tester) async {
      // Живьём этот случай недостижим: отменённых событий в базе сезона нет
      // ни одного из 2845 (проверено 2026-08-30).
      backend.responses[_matchPath] = playedMatch(voidedGoal: true);
      await openMatch(tester);

      expect(find.text('Отменено VAR'), findsOneWidget);
      expect(find.text('Гол'), findsOneWidget);
    });

    testWidgets('у матча без событий вместо ленты объяснение',
        (tester) async {
      backend.responses[_matchPath] = fixtures.matchDetail(
        id: 77,
        status: 'scheduled',
        homeScore: null,
        awayScore: null,
        attendance: null,
      );
      await openMatch(tester);

      expect(find.text('Событий пока нет'), findsOneWidget);
      // Сводка из нулей на месте несыгранного матча читалась бы как данные.
      expect(find.text('Замены'), findsNothing);
    });
  });

  group('шапка: две строки статуса (AC-3a.7)', () {
    testWidgets('сыгранный матч: старт и статус, без минуты', (tester) async {
      await openMatch(tester);

      expect(find.text('Завершён'), findsWidgets);
      expect(find.textContaining(' · '), findsNothing);
    });

    testWidgets(
      'идёт: «минута · статус» одной строкой, свой текст пустой ленты',
      (tester) async {
        backend.responses[_matchPath] = fixtures.matchDetail(
          id: 77,
          status: 'live',
          isLive: true,
          minute: 16,
          attendance: null,
        );
        await openMatch(tester);

        expect(find.text('16′ · Идёт'), findsOneWidget);
        expect(
          find.text('Матч идёт — события появятся здесь, как только случатся.'),
          findsOneWidget,
        );
        expect(find.textContaining('после начала матча'), findsNothing);
      },
    );

    testWidgets('не начался: пустая лента — прежний текст', (tester) async {
      backend.responses[_matchPath] = fixtures.matchDetail(
        id: 77,
        status: 'scheduled',
        homeScore: null,
        awayScore: null,
        attendance: null,
      );
      await openMatch(tester);

      expect(find.text('Не начался'), findsWidgets);
      expect(
        find.text('События появятся здесь после начала матча.'),
        findsOneWidget,
      );
    });
  });

  group('повторное открытие (AC-3a.6)', () {
    testWidgets('матч перезапрашивается при каждом входе на экран', (
      tester,
    ) async {
      await openMatch(tester);
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      final afterFirst = backend.requestsTo(_matchPath);

      await tester.tap(find.text('Оқжетпес'));
      await tester.pumpAndSettle();

      expect(backend.requestsTo(_matchPath), greaterThan(afterFirst));
    });
  });

  group('составы', () {
    testWidgets('схема и тренер подписаны, поле не рисуется', (tester) async {
      await openMatch(tester);

      expect(find.text('Схема'), findsNWidgets(2));
      expect(find.text('3-4-3'), findsOneWidget);
      expect(find.text('Ринат Әлиев'), findsOneWidget);
    });

    testWidgets('выход на замену виден в составе', (tester) async {
      await openMatch(tester);

      // Стрелки замен стоят в составе, а не только в ленте: §2.1 требует,
      // чтобы замена была видна там, где смотрят состав.
      expect(find.byIcon(Icons.arrow_downward), findsWidgets);
      expect(find.byIcon(Icons.arrow_upward), findsWidgets);
      expect(find.text('63′'), findsWidgets);
    });

    testWidgets('составов ещё нет — показано объяснение, а не пустота',
        (tester) async {
      backend.responses[_matchPath] = fixtures.matchDetail(
        id: 77,
        status: 'scheduled',
        homeScore: null,
        awayScore: null,
        attendance: null,
      );
      await openMatch(tester);

      expect(find.text('Составы не объявлены'), findsOneWidget);
    });
  });

  group('факты', () {
    testWidgets('посещаемость показана, пустые факты не рисуются',
        (tester) async {
      await openMatch(tester);

      expect(find.text('Зрителей'), findsOneWidget);
      // Разряды расставляет локаль: в русской это неразрывный пробел.
      expect(find.text('1 500'), findsOneWidget);
      expect(find.text('Вход свободный'), findsNothing);
    });

    testWidgets('внешние ссылки показываются, когда они есть',
        (tester) async {
      backend.responses[_matchPath] = playedMatch(
        ticketUrl: 'https://ticketon.kz/event',
        protocolUrl: 'https://kffleague.kz/protocol.pdf',
      );
      await openMatch(tester);

      expect(find.byType(ExternalLinkButton), findsNWidgets(2));
      expect(find.text('Билеты'), findsOneWidget);
      expect(find.text('Протокол матча'), findsOneWidget);
    });
  });

  group('офлайн', () {
    testWidgets('матч открывается из кеша с плашкой времени', (tester) async {
      backend.responses[_matchPath] = playedMatch(
        ticketUrl: 'https://ticketon.kz/event',
      );
      await openMatch(tester);
      expect(find.byType(DataAgeBanner), findsNothing);

      // Холодный старт на той же базе — как после перезапуска в офлайне.
      await tester.pumpWidget(const SizedBox.shrink());
      backend.offline = true;
      await openMatch(tester);

      expect(find.byType(DataAgeBanner), findsOneWidget);
      expect(find.text('Дастан Сатпаев'), findsWidgets);
      // Ссылка наружу в офлайне никуда не ведёт, поэтому её и нет.
      expect(find.byType(ExternalLinkButton), findsNothing);
    });
  });

  group('ожидание сети (AC-6a.4)', () {
    /// Холодный старт на той же базе и вход на матч без `pumpAndSettle`:
    /// проверкам нужен кадр до ответа сети, а не после.
    Future<void> reopenCold(WidgetTester tester) async {
      await tester.pumpWidget(const SizedBox.shrink());
      await pumpApp(
        tester,
        language: 'ru',
        backend: backend,
        database: database,
      );
      await tester.tap(find.text('Оқжетпес'));
      await tester.pump();
    }

    testWidgets('сеть успела — свежие данные без плашки, кеш не мелькает', (
      tester,
    ) async {
      backend.sequences[_matchPath] = [
        playedMatch(isLive: true, minute: 16),
        playedMatch(isLive: true, minute: 55, homeScore: 2),
      ];
      await openMatch(tester);
      backend.delay = const Duration(milliseconds: 300);
      await reopenCold(tester);

      await tester.pump(const Duration(milliseconds: 200));
      expect(find.text('16′ · Идёт'), findsNothing);
      expect(find.byType(CircularProgressIndicator), findsOneWidget);

      await tester.pump(const Duration(milliseconds: 200));
      await tester.pump();
      expect(find.text('55′ · Идёт'), findsOneWidget);
      expect(find.byType(DataAgeBanner), findsNothing);
    });

    testWidgets('сеть не успела за 700 мс — кеш с плашкой, ответ её снимает', (
      tester,
    ) async {
      backend.sequences[_matchPath] = [
        playedMatch(isLive: true, minute: 16),
        playedMatch(isLive: true, minute: 55, homeScore: 2),
      ];
      await openMatch(tester);
      backend.delay = const Duration(seconds: 2);
      await reopenCold(tester);

      await tester.pump(const Duration(milliseconds: 600));
      expect(find.text('16′ · Идёт'), findsNothing);

      await tester.pump(const Duration(milliseconds: 200));
      expect(find.text('16′ · Идёт'), findsOneWidget);
      expect(find.byType(DataAgeBanner), findsOneWidget);

      await tester.pump(const Duration(seconds: 2));
      await tester.pump();
      expect(find.text('55′ · Идёт'), findsOneWidget);
      expect(find.byType(DataAgeBanner), findsNothing);
      // Запрос один: не успевший за 700 мс не дублируется новым.
      expect(backend.requestsTo(_matchPath), 2);
    });

    testWidgets('неудачное обновление повторяется 3 раза через 5 с', (
      tester,
    ) async {
      backend.responses[_matchPath] = playedMatch(status: 'scheduled');
      await openMatch(tester);
      backend.failing.add(_matchPath);
      await reopenCold(tester);
      await tester.pumpAndSettle();
      final afterOpen = backend.requestsTo(_matchPath);
      expect(find.byType(DataAgeBanner), findsOneWidget);

      for (var retry = 1; retry <= 3; retry++) {
        await tester.pump(matchNetworkPatience.retryDelay);
        await tester.pump();
        expect(backend.requestsTo(_matchPath), afterOpen + retry);
      }
      await tester.pump(matchNetworkPatience.retryDelay * 2);
      expect(backend.requestsTo(_matchPath), afterOpen + 3);
      expect(find.byType(DataAgeBanner), findsOneWidget);
    });

    testWidgets('повтор, которому сеть ответила, снимает плашку', (
      tester,
    ) async {
      backend.responses[_matchPath] = playedMatch(status: 'scheduled');
      await openMatch(tester);
      backend.failing.add(_matchPath);
      await reopenCold(tester);
      await tester.pumpAndSettle();
      expect(find.byType(DataAgeBanner), findsOneWidget);

      backend.failing.remove(_matchPath);
      await tester.pump(matchNetworkPatience.retryDelay);
      await tester.pumpAndSettle();
      expect(find.byType(DataAgeBanner), findsNothing);
    });

    testWidgets('повторный вход в незавершённый матч ждёт сеть, а не память', (
      tester,
    ) async {
      backend.sequences[_matchPath] = [
        playedMatch(isLive: true, minute: 16),
        playedMatch(isLive: true, minute: 55, homeScore: 2),
      ];
      await openMatch(tester);
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();

      backend.delay = const Duration(milliseconds: 300);
      await tester.tap(find.text('Оқжетпес'));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 200));
      expect(find.text('16′ · Идёт'), findsNothing);

      await tester.pump(const Duration(milliseconds: 200));
      await tester.pump();
      expect(find.text('55′ · Идёт'), findsOneWidget);
    });

    testWidgets('сыгранный матч открывается из кеша сразу', (tester) async {
      await openMatch(tester);
      backend.delay = const Duration(seconds: 2);
      await reopenCold(tester);

      await tester.pump(const Duration(milliseconds: 50));
      expect(find.byType(CircularProgressIndicator), findsNothing);
      expect(find.text('Дастан Сатпаев'), findsWidgets);
      // Фоновый запрос дожидается своей задержки, иначе тест закончится с
      // висящим таймером.
      await tester.pump(const Duration(seconds: 2));
    });
  });

  group('живой матч', () {
    testWidgets('счёт и минута обновляются без действий пользователя',
        (tester) async {
      // Живьём этот случай недостижим: идущих матчей в базе нет
      // (проверено 2026-08-30), поэтому проверка идёт на фикстурах.
      backend.sequences[_matchPath] = [
        playedMatch(isLive: true, minute: 16),
        playedMatch(isLive: true, minute: 55, homeScore: 2),
      ];
      await openMatch(tester);

      expect(find.text('1:0'), findsOneWidget);
      expect(find.text('16′ · Идёт'), findsOneWidget);

      await tester.pump(liveRefreshInterval);
      await tester.pumpAndSettle();

      expect(find.text('2:0'), findsOneWidget);
      expect(find.text('55′ · Идёт'), findsOneWidget);
    });

    testWidgets('сыгранный матч не опрашивается', (tester) async {
      await openMatch(tester);
      final before = backend.requestsTo(_matchPath);

      await tester.pump(liveRefreshInterval);
      await tester.pumpAndSettle();

      // У завершённого матча счёт больше не меняется: опрос был бы тратой
      // батареи на неизменный ответ.
      expect(backend.requestsTo(_matchPath), before);
    });

    testWidgets('опрос прекращается, когда экран закрыт', (tester) async {
      backend.sequences[_matchPath] = [playedMatch(isLive: true, minute: 16)];
      await openMatch(tester);

      // Не `pageBack()`: он ищет кнопку по английской подсказке «Back», а
      // интерфейс в тесте русский, и подсказка у кнопки — «Назад».
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      final afterClose = backend.requestsTo(_matchPath);

      await tester.pump(liveRefreshInterval);
      await tester.pumpAndSettle();

      expect(backend.requestsTo(_matchPath), afterClose);
    });
  });
}
