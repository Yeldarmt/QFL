import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/features/catalog/team_screen.dart';
import 'package:qfl/features/profile/profile_screen.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

/// Экран битвы клубов (неделя 12, этап 3).
///
/// Проверяются критерии приёмки этапа: открывается ли экран встречей своего
/// клуба, зовёт ли выбрать клуб, когда его нет, объяснён ли отказ по порогу,
/// читаются ли подписи на русском, объяснён ли отказ загрузки. Разбор ответа
/// проверяется без кадров (`club_battle_test.dart`), сам расчёт встречи — на
/// бэкенде (`backend/tests/test_fantasy_club_battle.py`).
const _seriesPath = '/api/v1/fantasy/series/current/';
const _teamsPath = '/api/v1/teams/';
const _battlePath = '/api/v1/fantasy/rounds/25/club-battle/';
const _standingsPath = '/api/v1/fantasy/club-battle/standings/';
const _leaguesPath = '/api/v1/fantasy/leagues/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

/// Тур 25 подведён, тур 26 впереди: `roundToShow` открывает 25-й.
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

Map<String, Object?> _side(int club, {int? average = 52, int fans = 12}) => {
  'club': club,
  'average': average,
  'fans': fans,
};

Map<String, Object?> _meeting({
  required int match,
  required int home,
  required int away,
  required String outcome,
  Map<String, Object?>? homeSide,
  Map<String, Object?>? awaySide,
}) => {
  'match': match,
  'home': homeSide ?? _side(home),
  'away': awaySide ?? _side(away, average: 38, fans: 9),
  'outcome': outcome,
};

Map<String, Object?> _battle({
  int? myClub = 1,
  int threshold = 5,
  List<Map<String, Object?>>? meetings,
}) => {
  'round': 25,
  'my_club': myClub,
  'threshold': threshold,
  'meetings':
      meetings ??
      [
        _meeting(match: 11, home: 1, away: 2, outcome: 'home'),
        // Средние у чужой встречи другие намеренно: одинаковые числа на двух
        // встречах делали бы проверку своей неотличимой от чужой.
        _meeting(
          match: 12,
          home: 3,
          away: 4,
          outcome: 'draw',
          homeSide: _side(3, average: 44, fans: 7),
          awaySide: _side(4, average: 44, fans: 6),
        ),
      ],
};

Map<String, Object?> _row(int club, int place) => {
  'club': club,
  'place': place,
  'played': 3,
  'won': 2,
  'drawn': 0,
  'lost': 1,
  'points': 6,
  'average_total': 140,
};

FakeBackend _backend({Map<String, Object?>? battle}) => FakeBackend({
  _seriesPath: _series(),
  _leaguesPath: [
    {
      'id': 5,
      'kind': 'club',
      'name': null,
      'club': team(1, 'Қайрат', shortName: 'Қайрат'),
      'invite_code': null,
      'members_count': 12,
      'my_place': 3,
    },
  ],
  _teamsPath: [
    team(1, 'Қайрат', shortName: 'Қайрат'),
    team(2, 'Астана', shortName: 'Астана'),
    team(3, 'Тобыл', shortName: 'Тобыл'),
    team(4, 'Ақтөбе', shortName: 'Ақтөбе'),
  ],
  _battlePath: battle ?? _battle(),
  _standingsPath: [_row(2, 1), _row(1, 2), _row(3, 3), _row(4, 4)],
});

Future<void> _open(
  WidgetTester tester,
  FakeBackend backend, {
  String? language,
}) async {
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend,
    tokens: _tokens,
    now: () => _now,
    language: language,
  );
  // Адресом, а не тапами по списку лиг: вход с экрана лиг проверяется своим
  // тестом, а остальным путь к экрану — предусловие, а не предмет.
  GoRouter.of(
    tester.element(find.byType(Scaffold).first),
  ).go(AppRoutes.clubBattle);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('экран открывается встречей своего клуба', (tester) async {
    await _open(tester, _backend());

    expect(find.text('Клубтар шайқасы'), findsOneWidget);
    expect(find.text('Менің клубымның кездесуі'), findsOneWidget);
    // Средние баллы сторон — тем же `ScoreText`, что и счёт матча.
    expect(find.text('52:38'), findsOneWidget);
    // По скольким людям посчитано: вопрос, который человек задаёт первым.
    expect(find.text('12 жанкүйер'), findsOneWidget);
    expect(find.text('9 жанкүйер'), findsOneWidget);
    // Чужая встреча тура не потерялась и стоит ниже своей, и клуб в ней
    // назван так же, как на остальных экранах, — именем, а не латинским
    // кодом `short_name` источника (user-review этапа 3).
    expect(find.text('Турдың қалған кездесулері'), findsOneWidget);
    expect(find.text('Тобыл'), findsWidgets);
    expect(find.text('Серия кестесі'), findsOneWidget);
  });

  testWidgets('пояснение механики — по ⓘ листом, а не текстом в списке', (
    tester,
  ) async {
    await _open(tester, _backend(), language: 'ru');

    expect(find.textContaining('Очки клуба — среднее'), findsNothing);
    expect(find.text('Как устроена битва клубов?'), findsNothing);

    await tester.tap(find.byIcon(Icons.info_outline));
    await tester.pumpAndSettle();

    expect(find.text('Как устроена битва клубов?'), findsOneWidget);
    expect(find.textContaining('Очки клуба — среднее'), findsOneWidget);
  });

  testWidgets('клуб не выбран — экран зовёт его выбрать', (tester) async {
    await _open(tester, _backend(battle: _battle(myClub: null)));

    expect(find.text('Сүйікті клуб таңдалмаған'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Клуб таңдау'), findsOneWidget);
    expect(find.text('Менің клубымның кездесуі'), findsNothing);
    // Встречи тура и таблица от этого не пропадают: без них экран не объяснял
    // бы, во что человека зовут.
    expect(find.text('Тур кездесулері'), findsOneWidget);
    expect(find.text('Серия кестесі'), findsOneWidget);
  });

  testWidgets('кнопка выбора клуба уводит в профиль', (tester) async {
    await _open(tester, _backend(battle: _battle(myClub: null)));

    await tester.tap(find.widgetWithText(FilledButton, 'Клуб таңдау'));
    await tester.pumpAndSettle();

    // Профиль — соседний таб, и выбор клуба живёт там; второй его формы на
    // экране битвы нет намеренно.
    expect(find.byType(ProfileScreen), findsOneWidget);
    expect(find.text('Клубтар шайқасы'), findsNothing);
  });

  testWidgets('клуб во встрече открывается, как и в шапке матча', (
    tester,
  ) async {
    await _open(tester, _backend());

    // Тот же клуб показан в трёх местах экрана — карточка, строка чужой
    // встречи, таблица серии, — и молчащее из них выглядело бы сломанным.
    await tester.tap(find.text('Астана').first);
    await tester.pumpAndSettle();

    expect(find.byType(TeamScreen), findsOneWidget);
  });

  testWidgets('встреча не состоялась — сказано, почему', (tester) async {
    await _open(
      tester,
      _backend(
        battle: _battle(
          meetings: [
            // Средние у несостоявшейся встречи приезжают НЕПУСТЫМИ — так их
            // отдаёт бэкенд: он считает их по сыгравшим и только потом
            // отбрасывает встречу по порогу. Прежняя фикстура клала сюда
            // `null` и прятала дефект — экран показывал счёт несостоявшейся
            // встречи (user-review этапа 3).
            _meeting(
              match: 11,
              home: 1,
              away: 2,
              outcome: 'skipped',
              homeSide: _side(1, average: 35, fans: 3),
              awaySide: _side(2, average: 19, fans: 9),
            ),
          ],
        ),
      ),
    );

    // Числом, а не общими словами: порог назван, и его видно рядом с тем,
    // сколько болельщиков сыграло на самом деле.
    expect(
      find.text('Кездесу өтпеді: клубқа кемінде 5 ойнаған жанкүйер қажет'),
      findsOneWidget,
    );
    expect(find.text('3 жанкүйер'), findsOneWidget);
    // Счёта нет — прочерк, хотя средние в ответе есть: встреча не состоялась,
    // и её числа в зачёт не идут.
    expect(find.text('—'), findsWidgets);
    expect(find.text('35:19'), findsNothing);
  });

  testWidgets('клуб выбран, но в туре не играет', (tester) async {
    await _open(
      tester,
      _backend(
        battle: _battle(
          meetings: [
            _meeting(match: 12, home: 3, away: 4, outcome: 'draw'),
          ],
        ),
      ),
    );

    expect(find.text('Қайрат бұл турда ойнамайды'), findsOneWidget);
    expect(find.text('Тур кездесулері'), findsOneWidget);
  });

  testWidgets('в туре нет встреч вовсе', (tester) async {
    await _open(
      tester,
      _backend(battle: _battle(meetings: const [])),
    );

    expect(find.text('Турда кездесу жоқ'), findsOneWidget);
  });

  testWidgets('подписи читаются на русском', (tester) async {
    await _open(tester, _backend(), language: 'ru');

    expect(find.text('Битва клубов'), findsOneWidget);
    expect(find.text('Встреча моего клуба'), findsOneWidget);
    expect(find.text('Таблица серии'), findsOneWidget);
    expect(find.text('12 болельщиков'), findsOneWidget);
  });

  testWidgets('сети нет — экран объясняет отказ', (tester) async {
    await _open(tester, _backend()..offline = true);

    expect(find.text('Байланыс жоқ'), findsWidgets);
    expect(find.text('Менің клубымның кездесуі'), findsNothing);
  });

  testWidgets('вход в битву стоит на экране лиг', (tester) async {
    final backend = _backend();
    tester.view.physicalSize = const Size(900, 3600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);

    await pumpApp(tester, backend: backend, tokens: _tokens, now: () => _now);
    GoRouter.of(
      tester.element(find.byType(Scaffold).first),
    ).go(AppRoutes.leagues);
    await tester.pumpAndSettle();

    await tester.tap(find.text('Клубтар шайқасы'));
    await tester.pumpAndSettle();

    expect(find.text('Менің клубымның кездесуі'), findsOneWidget);
  });
}
