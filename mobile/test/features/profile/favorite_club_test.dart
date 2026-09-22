import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

const _mePath = '/api/v1/me/';
const _teamsPath = '/api/v1/teams/';
const _leaguesPath = '/api/v1/fantasy/leagues/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

Map<String, Object?> _me({int? favoriteTeam}) => {
  'id': 1,
  'phone': '+77010000002',
  'email': '',
  'display_name': 'Ерасыл',
  'favorite_team': favoriteTeam,
  'language': 'kk',
};

Map<String, Object?> _league({
  required int id,
  required String kind,
  Map<String, Object?>? club,
}) => {
  'id': id,
  'kind': kind,
  'name': null,
  'club': club,
  'invite_code': null,
  'members_count': 8,
  'my_place': 2,
};

/// Клуб в сокращённом виде — так его отдаёт карточка клубной лиги.
Map<String, Object?> _shortTeam(int id, String name) => {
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

FakeBackend _backend() => FakeBackend({
  _mePath: _me(),
  _teamsPath: [
    fullTeam(7, 'Қайрат'),
    fullTeam(8, 'Астана'),
  ],
  _leaguesPath: [_league(id: 1, kind: 'global')],
})..sequences[_mePath] = [_me(), _me(favoriteTeam: 7)];

Future<void> _openProfile(WidgetTester tester, FakeBackend backend) async {
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(tester, backend: backend, tokens: _tokens);
  await tester.tap(find.text('Профиль').last);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('любимый клуб не выбран — строка профиля это и показывает', (
    tester,
  ) async {
    await _openProfile(tester, _backend());

    expect(find.text('Сүйікті клуб'), findsOneWidget);
    expect(find.text('Таңдалмаған'), findsOneWidget);
  });

  testWidgets(
    'выбранный клуб уходит на сервер одним PATCH и появляется в строке',
    (tester) async {
      final backend = _backend()
        ..sequences[_leaguesPath] = [
          [_league(id: 1, kind: 'global')],
          [
            _league(id: 1, kind: 'global'),
            _league(id: 2, kind: 'club', club: _shortTeam(7, 'Қайрат')),
          ],
        ];

      await _openProfile(tester, backend);
      await tester.tap(find.text('Таңдалмаған'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Қайрат').last);
      await tester.pumpAndSettle();

      // Тело патча: клуб плюс те поля профиля, которые он и так содержит.
      // Одно поле этим клиентом не отправить — `PatchedMe.toJson` кладёт `null`
      // за каждое незаданное, а сервер на `display_name: null` отвечает 400
      // (обоснование — в `ProfileRepository.setFavoriteClub`).
      final patch = backend.requests
          .where((request) => request.method == 'PATCH')
          .single;
      expect(patch.path, _mePath);
      expect(
        patch.data,
        isA<Map<String, Object?>>()
            .having((body) => body['favorite_team'], 'favorite_team', 7)
            .having((body) => body['display_name'], 'display_name', 'Ерасыл'),
      );
      expect(find.text('Қайрат'), findsOneWidget);
      expect(find.text('Таңдалмаған'), findsNothing);
    },
  );

  testWidgets('после выбора клуба клубная лига появляется в списке сама', (
    tester,
  ) async {
    // Критерий приёмки: лига заводится не действием, а полем профиля, и
    // перечитать список обязан клиент — иначе выбор выглядел бы несработавшим.
    final backend = _backend()
      ..sequences[_leaguesPath] = [
        [_league(id: 1, kind: 'global')],
        [
          _league(id: 1, kind: 'global'),
          _league(id: 2, kind: 'club', club: _shortTeam(7, 'Қайрат')),
        ],
      ];

    await _openProfile(tester, backend);
    await tester.tap(find.text('Таңдалмаған'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қайрат').last);
    await tester.pumpAndSettle();

    await tester.tap(find.text('Лигалар').last);
    await tester.pumpAndSettle();

    expect(find.text('Қайрат лигасы'), findsOneWidget);
    // Объяснение «клубной лиги нет» с экрана ушло вместе с причиной.
    expect(
      find.text('Клуб лигасы жоқ: сүйікті клуб таңдалмаған.'),
      findsNothing,
    );
  });
}
