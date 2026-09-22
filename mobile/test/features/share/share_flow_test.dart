import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/share/share_providers.dart';
import 'package:qfl/features/share/widgets/round_share_card.dart';
import 'package:qfl/features/share/widgets/share_card.dart';
import 'package:qfl/features/share/widgets/squad_share_card.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_backend.dart';
import '../../support/fake_share.dart';
import '../../support/fixtures.dart';

/// Путь от кнопки «поделиться» до системного листа (§10, этап 8 недели 7).
///
/// Что нарисовано НА карточке — в `share_cards_test.dart`: снимок требует
/// живых кадров, и здесь рендерер подменён.
const _myTeamPath = '/api/v1/fantasy/my-team/';
const _seriesPath = '/api/v1/fantasy/series/current/';
const _pricesPath = '/api/v1/fantasy/players/';
const _teamsPath = '/api/v1/teams/';
const _pointsPath = '/api/v1/fantasy/rounds/25/points/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

final _now = DateTime.utc(2026, 9, 15, 12);

String _position(int id) => switch (id) {
  1 || 2 => 'GK',
  <= 7 => 'DEF',
  <= 12 => 'MID',
  _ => 'FWD',
};

Map<String, Object?> _player(int id) => {
  'id': id,
  'name': 'Ойыншы Нөмір$id',
  'first_name': 'Ойыншы',
  'last_name': 'Нөмір$id',
  'photo_url_avatar': 'https://example.test/player.png',
  'position': _position(id),
};

/// Клуб строки состава: три клуба по кругу, у каждого своя форма.
///
/// Трое, а не один: §4.1 разрешает взять из клуба не больше трёх, и состав из
/// пятнадцати одноклубников не бывает. Заодно видно, что ждать формы холст
/// будет по одной на клуб, а не по одной на игрока.
Map<String, Object?> _club(int id) {
  final club = 1 + id % 3;
  return team(
    club,
    'Клуб $club',
    shortName: 'КЛ$club',
    logoUrl: 'https://example.test/club$club.png',
    kitImageUrl: 'https://example.test/kit$club.png',
  );
}

Map<String, Object?> _row(int id, {required bool starter, int? benchOrder}) =>
    squadRow(
      id,
      position: _position(id),
      starter: starter,
      club: _club(id),
      benchOrder: benchOrder,
      captain: id == 11,
      viceCaptain: id == 1,
      photoUrlAvatar: 'https://example.test/player.png',
    );

Map<String, Object?> _squad() => {
  'rows': [
    for (var id = 1; id <= 11; id++) _row(id, starter: true),
    for (var id = 12; id <= 15; id++)
      _row(id, starter: false, benchOrder: id - 11),
  ],
  'is_inherited': false,
};

/// Прайс-лист серии: из него карточка берёт клуб игрока и ссылку на логотип.
List<Map<String, Object?>> _prices() => [
  for (var id = 1; id <= 15; id++)
    {
      'id': id,
      'player': _player(id),
      'club': {
        'id': 1,
        'name': 'Қайрат',
        'name_ru': 'Кайрат',
        'logo_url': 'https://example.test/kairat.png',
        'primary_color': '#F5C04E',
        'kit_primary_color': '#F5C04E',
        'kit_secondary_color': '#000000',
        'kit_image_url': '',
      },
      'price': '5.0',
      'position': _position(id),
      ...emptyPriceShowcase,
    },
];

Map<String, Object?> _myTeam({bool withSquad = true}) => {
  'id': 7,
  'name': 'Менің командам',
  'series': 1,
  'budget_left': '2.0',
  'chips_used': <String, int>{},
  'emblem_symbol': 'shield',
  'emblem_color': 'gold',
  'round': fantasyRound(
    deadlineAt: '2026-09-22T12:00:00.000Z',
    status: 'upcoming',
  ),
  'squad': withSquad ? _squad() : null,
  'free_transfers': 1,
  'transfer_baseline': <int>[],
  'chip': null,
};

Map<String, Object?> _series() => {
  'id': 1,
  'name': 'Күзгі сериясы',
  'name_ru': 'Осенняя серия',
  'season': 2026,
  'start_round': 23,
  'end_round': 30,
  'budget': '100.0',
  'wildcard_available': false,
  'injuries_supported': false,
  'current_round': null,
  'rounds': [fantasyRound()],
};

Map<String, Object?> _points({Object? reckoning = _reckoning}) => {
  'round': fantasyRound(),
  'team': {
    'id': 7,
    'name': 'Менің командам',
    'emblem_symbol': 'shield',
    'emblem_color': 'gold',
  },
  'squad': _squad(),
  'entries': [
    {
      'id': 1,
      'player': _player(11),
      'match': 1,
      'event': null,
      'rule_code': 'goal',
      'points': 4,
      'is_voided': false,
    },
  ],
  'matches': <Object?>[],
  'chip': null,
  'points': 8,
  'transfer_cost': 0,
  'adjustment': null,
  'total': 8,
  'rank': 3,
  'reckoning': reckoning,
};

const Map<String, Object?> _reckoning = {
  'counted': [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
  'captain': 11,
  'captain_multiplier': 2,
  'substitutions': <Object?>[],
};

FakeBackend _backend({bool withSquad = true, Object? reckoning = _reckoning}) =>
    FakeBackend({
      _myTeamPath: _myTeam(withSquad: withSquad),
      _seriesPath: _series(),
      _pricesPath: _prices(),
      _teamsPath: <Object?>[],
      _pointsPath: _points(reckoning: reckoning),
    });

/// Открывает «Мою команду» с подменёнными рендерером и листом.
Future<void> _openFantasy(
  WidgetTester tester, {
  required FakeCardRenderer renderer,
  required FakeShareChannel share,
  FakeAnalytics? analytics,
  FakeBackend? backend,
}) async {
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend ?? _backend(),
    tokens: _tokens,
    now: () => _now,
    analytics: analytics,
    overrides: [
      cardRendererProvider.overrideWithValue(renderer),
      shareChannelProvider.overrideWithValue(share),
    ],
  );
  await tester.tap(find.text('Фэнтези').last);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('состав уходит в лист картинкой и подписью на языке интерфейса', (
    tester,
  ) async {
    final renderer = FakeCardRenderer();
    final share = FakeShareChannel();
    final analytics = FakeAnalytics();
    await _openFantasy(
      tester,
      renderer: renderer,
      share: share,
      analytics: analytics,
    );

    await tester.tap(find.byTooltip('Бөлісу'));
    await tester.pumpAndSettle();

    expect(renderer.card, isA<SquadShareCard>());
    expect(renderer.size, shareCardSize);
    expect(share.captions, ['QFL, 25-тур: менің құрамым']);
    expect(share.fileNames, ['qfl-squad-25.png']);
    // §9: поверхность, с которой поделились, — состав, а не лига. Событие
    // уходит из сервиса, а не от кнопки, и только когда лист ДЕЙСТВИТЕЛЬНО
    // открылся: три поверхности иначе разъехались бы тремя копиями вызова.
    expect(analytics.parametersOf('invite_shared'), {'surface': 'squad'});
  });

  testWidgets('формы состава ждут загрузки до снимка', (tester) async {
    // Форма приходит `Image.network`: не дождавшись её, снимок положил бы на
    // холст пустоту вместо футболки — и даже не заливку цветом формы
    // (решение 6 kickoff недели 7). Ждут теперь именно формы: фотографии с
    // карточки ушли, их место заняла футболка (этап 3 недели 10).
    final renderer = FakeCardRenderer();
    await _openFantasy(
      tester,
      renderer: renderer,
      share: FakeShareChannel(),
    );

    await tester.tap(find.byTooltip('Бөлісу'));
    await tester.pumpAndSettle();

    // По ссылке на клуб, а не на игрока: форма у одноклубников одна и та же,
    // и ждать её трижды значило бы трижды её и грузить.
    expect(renderer.images.toSet(), {
      'https://example.test/kit1.png',
      'https://example.test/kit2.png',
      'https://example.test/kit3.png',
    });
  });

  testWidgets('без собранного состава кнопки шеринга нет', (tester) async {
    // Картинка пустого поля показала бы одиннадцать пустых мест — делиться
    // нечем, и кнопка обещала бы действие без содержания.
    await _openFantasy(
      tester,
      renderer: FakeCardRenderer(),
      share: FakeShareChannel(),
      backend: _backend(withSquad: false),
    );

    expect(find.byTooltip('Бөлісу'), findsNothing);
  });

  testWidgets('гостю кнопки шеринга нет', (tester) async {
    await pumpApp(tester);
    await tester.tap(find.text('Фэнтези').last);
    await tester.pumpAndSettle();

    expect(find.byTooltip('Бөлісу'), findsNothing);
  });

  testWidgets('итог тура уходит в лист с числом в подписи', (tester) async {
    final renderer = FakeCardRenderer();
    final share = FakeShareChannel();
    final analytics = FakeAnalytics();
    await _openFantasy(
      tester,
      renderer: renderer,
      share: share,
      analytics: analytics,
    );

    await tester.tap(find.byTooltip('Ұпайлар'));
    await tester.pumpAndSettle();
    await tester.tap(find.byTooltip('Бөлісу'));
    await tester.pumpAndSettle();

    expect(renderer.card, isA<RoundShareCard>());
    expect(share.captions, ['QFL, 25-тур қорытындысы: 8']);
    expect(share.fileNames, ['qfl-round-25.png']);
    expect(analytics.parametersOf('invite_shared'), {'surface': 'round'});
  });

  testWidgets('неподведённым туром поделиться нельзя', (tester) async {
    // Расклада нет — очки не считали ни разу, и картинка показала бы ноль
    // там, где итога просто нет (§4.3).
    await _openFantasy(
      tester,
      renderer: FakeCardRenderer(),
      share: FakeShareChannel(),
      backend: _backend(reckoning: null),
    );

    await tester.tap(find.byTooltip('Ұпайлар'));
    await tester.pumpAndSettle();

    expect(find.byTooltip('Бөлісу'), findsNothing);
  });

  testWidgets('отказ листа объясняется строкой, а не молчанием', (
    tester,
  ) async {
    final share = FakeShareChannel()..fails = true;
    final analytics = FakeAnalytics();
    await _openFantasy(
      tester,
      renderer: FakeCardRenderer(),
      share: share,
      analytics: analytics,
    );

    await tester.tap(find.byTooltip('Бөлісу'));
    await tester.pumpAndSettle();

    expect(find.text('Бөлісу мүмкін болмады'), findsOneWidget);
    // Не открывшийся лист — это не «поделились»: событие §9 считает
    // отправленные приглашения, а не нажатия на кнопку.
    expect(analytics.countOf('invite_shared'), 0);
  });

  testWidgets('ненарисованная картинка листа не открывает', (tester) async {
    final renderer = FakeCardRenderer()..fails = true;
    final share = FakeShareChannel();
    await _openFantasy(tester, renderer: renderer, share: share);

    await tester.tap(find.byTooltip('Бөлісу'));
    await tester.pumpAndSettle();

    expect(share.captions, isEmpty);
    expect(find.text('Бөлісу мүмкін болмады'), findsOneWidget);
  });
}
