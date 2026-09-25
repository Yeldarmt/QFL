import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
// `Override` живёт в `misc.dart`: основная библиотека Riverpod 3 его не
// экспортирует, хотя `ProviderScope.overrides` требует именно его.
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/share/share_providers.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fake_share.dart';
import '../../support/fixtures.dart';

const _leaguesPath = '/api/v1/fantasy/leagues/';
const _joinPath = '/api/v1/fantasy/leagues/join/';
const _mePath = '/api/v1/me/';
const _teamsPath = '/api/v1/teams/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _pointsPath = '/api/v1/fantasy/rounds/25/points/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

String _standingsPath(int league) =>
    '/api/v1/fantasy/leagues/$league/standings/';

/// Клуб в сокращённом виде — так его отдаёт карточка клубной лиги.
Map<String, Object?> _club(int id, String name) => {
  'id': id,
  'name': name,
  'name_ru': name,
  'name_kk': name,
  'name_en': name,
  'logo_url': '',
  'short_name': name,
  'primary_color': null,
  'kit_primary_color': '#5A6068',
  'kit_secondary_color': '#FFFFFF',
  'kit_image_url': '',
};

/// Лига в списке «Мои лиги».
///
/// Имя по умолчанию пустое: так контракт отдаёт общую и клубную лиги, и это
/// главный случай, который список обязан переживать.
Map<String, Object?> _league({
  required int id,
  required String kind,
  String? name,
  Map<String, Object?>? club,
  String? inviteCode,
  int members = 12,
  int place = 3,
}) => {
  'id': id,
  'kind': kind,
  'name': name,
  'club': club,
  'invite_code': inviteCode,
  'members_count': members,
  'my_place': place,
};

/// Строка таблицы лиги.
Map<String, Object?> _standing({
  required int teamId,
  required int place,
  int? placeChange,
  int roundPoints = 10,
  int total = 40,
}) => {
  'team': {
    'id': teamId,
    'name': 'Команда $teamId',
    'emblem_symbol': 'shield',
    'emblem_color': 'gold',
  },
  'place': place,
  'place_change': placeChange,
  'round_points': roundPoints,
  'total': total,
};

/// Страница таблицы: смещение, а не курсор (§6.3 — исключение для таблиц лиг).
Map<String, Object?> _page(List<Map<String, Object?>> rows, int count) => {
  'count': count,
  'results': rows,
  'next': null,
  'previous': null,
};

/// Конверт отказа, как его собирает `config/exceptions.py`.
Map<String, Object?> _refusal(String code) => {
  'code': code,
  'detail': 'Текст для логов, пользователю не показывается.',
  'fields': null,
};

/// Серия с одним сыгранным туром — её спрашивает экран очков (§4.3).
Map<String, Object?> _series({List<Map<String, Object?>> phases = const []}) =>
    fantasySeries(phases: phases);

Map<String, Object?> _me({int? favoriteTeam}) => {
  'id': 1,
  'phone': '+77010000002',
  'email': '',
  'display_name': 'Ерасыл',
  'favorite_team': favoriteTeam,
  'language': 'kk',
};

/// Открывает таб лиг тем же путём, что и пользователь.
Future<void> _openLeagues(
  WidgetTester tester,
  FakeBackend backend, {
  FakeAnalytics? analytics,
  List<Override> overrides = const [],
}) async {
  // Высокий экран: список лиг и таблица не должны обрезаться, иначе `find`
  // не видит строку, которая в приложении есть.
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend,
    tokens: _tokens,
    analytics: analytics,
    overrides: overrides,
  );
  await tester.tap(find.text('Лигалар').last);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets(
    'команды нет — таб лиг зовёт собрать состав, а не показывает отказ',
    (tester) async {
      // Все три пути лиг спрашивают команду и отвечают на её отсутствие 404
      // `team_not_found` (`views.py`, `own_team`).
      final backend = FakeBackend({_leaguesPath: _refusal('team_not_found')})
        ..statuses[_leaguesPath] = [404];

      await _openLeagues(tester, backend);

      expect(find.text('Алдымен құрам жинаңыз'), findsOneWidget);
      expect(
        find.widgetWithText(FilledButton, 'Фэнтезиге өту'),
        findsOneWidget,
      );
      // Общей подписи отказа быть не должно: это состояние, а не сбой.
      expect(find.text('Команда табылмады'), findsNothing);
    },
  );

  testWidgets(
    'автоматические лиги подписаны клиентом, пустое имя список не ломает',
    (tester) async {
      final backend = FakeBackend({
        _leaguesPath: [
          _league(id: 1, kind: 'global', members: 32, place: 9),
          _league(
            id: 2,
            kind: 'club',
            club: _club(7, 'Қайрат'),
            members: 8,
            place: 2,
          ),
        ],
      });

      await _openLeagues(tester, backend);

      // Подписи собраны клиентом из вида и клуба: сервер имени не присылал.
      expect(find.text('Жалпы лига'), findsOneWidget);
      expect(find.text('Қайрат лигасы'), findsOneWidget);
      expect(find.text('32 қатысушы · 9-орын'), findsOneWidget);
      // Секция мини-лиг пуста — вместо неё приглашение завести свою (§2.1).
      expect(find.text('Достарыңызбен ойнаңыз'), findsOneWidget);
    },
  );

  testWidgets(
    'любимый клуб не выбран — клубной лиги нет, и экран это объясняет',
    (tester) async {
      final backend = FakeBackend({
        _leaguesPath: [_league(id: 1, kind: 'global')],
      });

      await _openLeagues(tester, backend);

      expect(
        find.text('Клуб лигасы жоқ: сүйікті клуб таңдалмаған.'),
        findsOneWidget,
      );
      // Объяснение с действием: клубная лига заводится полем в профиле.
      expect(find.widgetWithText(TextButton, 'Клуб таңдау'), findsOneWidget);
    },
  );

  testWidgets(
    'мини-лига создана — код приглашения показан и копируется одним действием',
    (tester) async {
      final backend =
          FakeBackend({
              _leaguesPath: [_league(id: 1, kind: 'global')],
            })
            ..sequences[_leaguesPath] = [
              [_league(id: 1, kind: 'global')],
              _league(
                id: 5,
                kind: 'mini',
                name: 'Достар',
                inviteCode: 'ABCD2345',
                members: 1,
                place: 1,
              ),
            ];

      final copied = <String>[];
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
        SystemChannels.platform,
        (call) async {
          if (call.method == 'Clipboard.setData') {
            copied.add(
              (call.arguments as Map<Object?, Object?>)['text']! as String,
            );
          }
          return null;
        },
      );
      addTearDown(
        () => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(
          SystemChannels.platform,
          null,
        ),
      );

      final share = FakeShareChannel();
      final analytics = FakeAnalytics();
      await _openLeagues(
        tester,
        backend,
        analytics: analytics,
        overrides: [shareChannelProvider.overrideWithValue(share)],
      );
      await tester.tap(find.byTooltip('Мини-лига құру'));
      await tester.pumpAndSettle();
      await tester.enterText(find.byType(TextField), 'Достар');
      // Кнопка листа, а не одноимённая в приглашающем блоке под ним.
      await tester.tap(find.widgetWithText(FilledButton, 'Лига құру').last);
      await tester.pumpAndSettle();

      expect(find.text('Шақыру коды: ABCD2345'), findsOneWidget);

      await tester.tap(find.byTooltip('Кодты көшіру'));
      await tester.pumpAndSettle();

      expect(copied, ['ABCD2345']);
      expect(find.text('Код көшірілді'), findsOneWidget);

      // Первый снек ещё висит, а `ScaffoldMessenger` выстраивает их в очередь:
      // без ожидания второй просто не покажется, и проверка ниже ловила бы
      // очередь, а не отсутствие подтверждения.
      await tester.pump(const Duration(seconds: 5));
      await tester.pumpAndSettle();

      // Вторая кнопка отдаёт приглашение целиком системным листом: подпись,
      // код и ссылку. Код в тексте продублирован намеренно — пока ссылка идёт
      // своей схемой и в мессенджере не кликается, ввод кода руками остаётся
      // единственным работающим путём для приглашённого.
      await tester.tap(find.byTooltip('Шақыруды бөлісу'));
      await tester.pumpAndSettle();

      expect(share.texts.last, contains('ABCD2345'));
      expect(share.texts.last, contains('qfl://leagues/join/ABCD2345'));
      // В буфер приглашение больше не кладётся: лист человек видит сам, и
      // копия в буфере была бы вторым, невидимым следствием одного нажатия.
      expect(copied, ['ABCD2345']);
      // §9: лига создана и приглашение отправлено — по одному разу. Копирование
      // кода событием не считается: поделились не им, а приглашением, и
      // `invite_shared` от нажатия на соседнюю кнопку не удваивается.
      expect(analytics.countOf('league_created'), 1);
      expect(analytics.parametersOf('invite_shared'), {'surface': 'league'});
    },
  );

  testWidgets('вступление по ссылке отличается в отчёте от ввода кода', (
    tester,
  ) async {
    // §3.2 объявляет мессенджеры каналом роста, и «приглашение отправили → по
    // нему вступили» — единственная пара событий, которой это проверяется.
    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global')],
      _joinPath: _league(
        id: 5,
        kind: 'mini',
        name: 'Достар',
        inviteCode: 'ABCD2345',
        members: 2,
        place: 2,
      ),
    });
    final analytics = FakeAnalytics();
    await _openLeagues(
      tester,
      backend,
      analytics: analytics,
    );

    final context = tester.element(find.byType(NavigationBar));
    GoRouter.of(context).go('qfl://leagues/join/ABCD2345');
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Лигаға кіру'));
    await tester.pumpAndSettle();

    expect(analytics.parametersOf('league_joined'), {'via': 'link'});
  });

  testWidgets('ссылка-приглашение подставляет код в форму вступления', (
    tester,
  ) async {
    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global')],
    });
    await _openLeagues(tester, backend);

    final context = tester.element(find.byType(NavigationBar));
    GoRouter.of(context).go('qfl://leagues/join/ABCD2345');
    await tester.pumpAndSettle();

    // Критерий этапа: человеку остаётся подтвердить, а не переписывать код из
    // сообщения руками.
    final field = tester.widget<TextField>(find.byType(TextField));
    expect(field.controller?.text, 'ABCD2345');
    expect(find.widgetWithText(FilledButton, 'Лигаға кіру'), findsOneWidget);
  });

  testWidgets(
    'неверный код, код чужой серии и полная лига подписаны по-разному',
    (tester) async {
      final backend =
          FakeBackend({
              _leaguesPath: [_league(id: 1, kind: 'global')],
              _joinPath: _refusal('league_code_invalid'),
            })
            ..statuses[_joinPath] = [400]
            ..sequences[_joinPath] = [
              _refusal('league_code_invalid'),
              _refusal('league_foreign_series'),
              _refusal('league_full'),
            ];

      await _openLeagues(tester, backend);
      await tester.tap(find.byTooltip('Кодпен кіру'));
      await tester.pumpAndSettle();

      for (final expected in [
        'Шақыру коды жарамады',
        'Бұл лига басқа серияда ойнайды',
        'Лига толды',
      ]) {
        await tester.enterText(find.byType(TextField), 'ABCD2345');
        await tester.tap(find.widgetWithText(FilledButton, 'Лигаға кіру'));
        await tester.pumpAndSettle();

        expect(find.text(expected), findsOneWidget, reason: expected);
      }
    },
  );

  testWidgets('таблица длиннее страницы дочитывается смещением и без дублей', (
    tester,
  ) async {
    // Тридцать две строки при странице в двадцать: вторая страница приходит
    // со смещением, а первая её строка повторяет последнюю из первой — так
    // ведёт себя смещение по таблице, которая пересчитывается на ходу.
    final first = [
      for (var place = 1; place <= 20; place++)
        _standing(teamId: place, place: place, total: 100 - place),
    ];
    final second = [
      _standing(teamId: 20, place: 20, total: 80),
      for (var place = 21; place <= 32; place++)
        _standing(teamId: place, place: place, total: 100 - place),
    ];
    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global', members: 32)],
      _standingsPath(1): _page(first, 32),
    })..sequences[_standingsPath(1)] = [_page(first, 32), _page(second, 32)];

    await _openLeagues(tester, backend);
    await tester.tap(find.text('Жалпы лига'));
    await tester.pumpAndSettle();

    expect(find.text('Команда 1'), findsOneWidget);
    // Вторая страница пришла сама: первая экран не заполнила, а прокручивать
    // в таком списке нечего — событий прокрутки не будет.
    expect(backend.requestsTo(_standingsPath(1)), 2);
    final offsets = backend.requests
        .where((request) => request.path == _standingsPath(1))
        .map((request) => request.queryParameters['offset'])
        .toList();
    expect(offsets, [0, 20]);
    // Дубль двадцатой строки во вторую страницу не попал.
    expect(find.text('Команда 20'), findsOneWidget);
    expect(find.text('Команда 32'), findsOneWidget);
  });

  testWidgets('изменение места за тур видно направлением, а не только цветом', (
    tester,
  ) async {
    // Дерево семантики в тестах по умолчанию не собирается, а подпись
    // направления — единственное, что делает стрелку доступной без цвета.
    // Ручка снимается в конце теста, а не через `addTearDown`: проверка
    // «все ручки сняты» идёт раньше, чем tearDown.
    final semantics = tester.ensureSemantics();

    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global', members: 3)],
      _standingsPath(1): _page([
        _standing(teamId: 1, place: 1, placeChange: 2, total: 60),
        _standing(teamId: 2, place: 2, placeChange: -1, total: 50),
        // Первый посчитанный тур: сравнивать не с чем, и ноль тут соврал бы.
        _standing(teamId: 3, place: 3, total: 30),
      ], 3),
    });

    await _openLeagues(tester, backend);
    await tester.tap(find.text('Жалпы лига'));
    await tester.pumpAndSettle();

    expect(find.byIcon(Icons.arrow_drop_up), findsOneWidget);
    expect(find.byIcon(Icons.arrow_drop_down), findsOneWidget);
    // Направление доступно и без цвета — подписью для скринридера.
    // Направление доступно и без цвета — подписью для скринридера.
    expect(
      tester.getSemantics(find.byIcon(Icons.arrow_drop_up)).label,
      '2 орын жоғарылады',
    );
    expect(
      tester.getSemantics(find.byIcon(Icons.arrow_drop_down)).label,
      '1 орын төмендеді',
    );
    semantics.dispose();
  });

  testWidgets('строка таблицы открывает расшифровку очков этой команды', (
    tester,
  ) async {
    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global', members: 2)],
      _standingsPath(1): _page([
        _standing(teamId: 41, place: 1, total: 60),
        _standing(teamId: 42, place: 2, total: 50),
      ], 2),
      _mePath: _me(),
      _teamsPath: <Object?>[],
      _seriesPath: _series(),
      // Тело расшифровки здесь не проверяется — её экран покрыт своими
      // тестами (этап 6). Важно, за ЧЬЮ команду ушёл запрос.
      _pointsPath: _refusal('squad_hidden'),
    })..statuses[_pointsPath] = [403];

    await _openLeagues(tester, backend);
    await tester.tap(find.text('Жалпы лига'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Команда 42'));
    await tester.pumpAndSettle();

    // Экран очков спрашивает серию и туры сам; здесь важно, что запрос ушёл
    // за ЧУЖОЙ командой — тем самым параметром, который оставил этап 6.
    final asked = backend.requests
        .where((request) => request.path.contains('/points/'))
        .map((request) => request.queryParameters['team'])
        .toList();
    expect(asked, isNotEmpty);
    expect(asked.first, 42);
  });

  testWidgets('фаз у серии нет — переключателя над таблицей тоже нет', (
    tester,
  ) async {
    // Серия без фаз — состояние всякой серии до того, как администратор их
    // разложил. Таблица обязана выглядеть ровно как до недели 12.
    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global', members: 2)],
      _standingsPath(1): _page([
        _standing(teamId: 41, place: 1, total: 60),
        _standing(teamId: 42, place: 2, total: 50),
      ], 2),
      _seriesPath: _series(),
    });

    await _openLeagues(tester, backend);
    await tester.tap(find.text('Жалпы лига'));
    await tester.pumpAndSettle();

    expect(find.text('Бүкіл маусым'), findsNothing);
    expect(find.text('Команда 41'), findsOneWidget);
  });

  testWidgets('выбор фазы перечитывает таблицу с первой страницы', (
    tester,
  ) async {
    final whole = [
      _standing(teamId: 41, place: 1, total: 60),
      _standing(teamId: 42, place: 2, total: 50),
    ];
    // В фазе порядок обратный: совпадение сумм можно было бы списать на
    // случайность, перевёрнутый порядок — нет.
    final october = [
      _standing(teamId: 42, place: 1),
      _standing(teamId: 41, place: 2, total: 10),
    ];
    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global', members: 2)],
      _standingsPath(1): _page(whole, 2),
      _seriesPath: _series(
        phases: [
          fantasyPhase(id: 5, name: 'Қазан', firstRound: 24, lastRound: 25),
        ],
      ),
    })..sequences[_standingsPath(1)] = [_page(whole, 2), _page(october, 2)];

    await _openLeagues(tester, backend);
    await tester.tap(find.text('Жалпы лига'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қазан'));
    await tester.pumpAndSettle();

    final asked = backend.requests
        .where((request) => request.path == _standingsPath(1))
        .map(
          (request) => (
            phase: request.queryParameters['phase'],
            offset: request.queryParameters['offset'],
          ),
        )
        .toList();
    // Первый запрос — за всю серию (параметра нет), второй — за фазой и снова
    // с нуля: страницы, дочитанные под одной фазой, к другой не относятся.
    expect(asked, [(phase: null, offset: 0), (phase: 5, offset: 0)]);
    // Края фазы подписаны номерами туров: имя месяца не говорит, что вошло.
    expect(find.text('24–25-турлар'), findsOneWidget);
  });

  testWidgets('возврат к «за всю серию» снимает параметр фазы', (
    tester,
  ) async {
    final rows = [_standing(teamId: 41, place: 1, total: 60)];
    final backend = FakeBackend({
      _leaguesPath: [_league(id: 1, kind: 'global', members: 1)],
      _standingsPath(1): _page(rows, 1),
      _seriesPath: _series(
        phases: [
          fantasyPhase(id: 5, name: 'Қазан', firstRound: 24, lastRound: 25),
        ],
      ),
    });

    await _openLeagues(tester, backend);
    await tester.tap(find.text('Жалпы лига'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қазан'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Бүкіл маусым'));
    await tester.pumpAndSettle();

    // Возврат стоит нуля запросов: таблица за всю серию уже загружена, и своё
    // состояние листания она сохранила — у каждой фазы оно своё.
    expect(backend.requestsTo(_standingsPath(1)), 2);
    expect(find.text('24–25-турлар'), findsNothing);
  });
}
