import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/share/widgets/round_share_card.dart';
import 'package:qfl/features/share/widgets/share_card.dart';
import 'package:qfl/features/share/widgets/squad_share_card.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Что попадает НА картинку (критерии приёмки этапа 8 недели 7).
///
/// Карточки проверяются кадрами, а путь до системного листа — отдельно
/// (`share_flow_test.dart`): снимок в тесте не снимается, а состав на холсте
/// без кадров не проверить.
String _position(int id) => switch (id) {
  1 => 'GK',
  <= 5 => 'DEF',
  <= 9 => 'MID',
  _ => 'FWD',
};

PlayerShort _player(int id) => PlayerShort(
  id: id,
  name: 'Ойыншы Нөмір$id',
  firstName: 'Ойыншы',
  lastName: 'Нөмір$id',
  position: PositionEnum.values.byName(_position(id).toLowerCase()),
  photoUrlAvatar: '',
);

SquadPlayer _row(int id, {required bool starter, int? benchOrder}) =>
    SquadPlayer(
      player: _player(id),
      club: null,
      isStarter: starter,
      benchOrder: benchOrder,
      isCaptain: id == 11,
      isViceCaptain: id == 1,
    );

/// Состав 1-4-4-2 плюс четверо на скамейке.
Squad _squad() => Squad(
  rows: [
    for (var id = 1; id <= 11; id++) _row(id, starter: true),
    for (var id = 12; id <= 15; id++)
      _row(id, starter: false, benchOrder: id - 11),
  ],
  isInherited: false,
);

/// Прайс-лист серии: клуб игрока приходит только отсюда.
PriceCatalog _catalog() => PriceCatalog.of([
  for (var id = 1; id <= 15; id++)
    PlayerPrice(
      id: id,
      player: _player(id),
      club: const TeamShort(
        id: 1,
        name: 'Қайрат',
        nameRu: 'Кайрат',
        logoUrl: 'https://example.test/kairat.png',
        primaryColor: '#F5C04E',
        kitPrimaryColor: '#F5C04E',
        kitSecondaryColor: '#000000',
      ),
      price: '5.0',
      position: _player(id).position,
      // Карточка шеринга их не рисует — пусто, а не выдуманные числа.
      seasonStats: null,
      points: null,
      form: const [],
      formAverage: null,
      ownership: null,
      availability: null,
    ),
]);

RoundPoints _points({int? total = 20, String? chip}) => RoundPoints(
  round: FantasyRoundShort(
    id: 78,
    round: 25,
    deadlineAt: DateTime.utc(2026, 9, 8, 12),
    status: FantasyRoundStatusEnum.valueFinal,
  ),
  team: const TeamRef(id: 7, name: 'Менің командам'),
  squad: _squad(),
  entries: [
    PointsEntry(
      id: 1,
      player: _player(11),
      match: 1,
      ruleCode: 'goal',
      points: 4,
      isVoided: false,
    ),
  ],
  matches: const [],
  chip: chip == null ? null : ChipEnum.values.byName(chip),
  points: 20,
  transferCost: 4,
  adjustment: null,
  total: total,
  rank: 3,
  reckoning: const Reckoning(
    counted: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11],
    captain: 11,
    captainMultiplier: 2,
    substitutions: [],
  ),
);

/// Холст ровно того размера, которым карточка уходит в мессенджер.
Widget _wrap(Widget card, {bool logosEnabled = true}) => ProviderScope(
  overrides: [clubLogosEnabledProvider.overrideWithValue(logosEnabled)],
  child: MaterialApp(
    theme: AppTheme.dark,
    locale: const Locale('kk'),
    localizationsDelegates: AppL10n.localizationsDelegates,
    supportedLocales: AppL10n.supportedLocales,
    home: Center(child: SizedBox.fromSize(size: shareCardSize, child: card)),
  ),
);

Widget _squadCard() => SquadShareCard(
  layout: SquadLayout.of(_squad()),
  round: 25,
  teamName: 'Менің командам',
  catalog: _catalog(),
);

void main() {
  group('карточка состава', () {
    testWidgets('показывает одиннадцать стартовых и не показывает скамейку', (
      tester,
    ) async {
      await tester.pumpWidget(_wrap(_squadCard()));

      for (var id = 1; id <= 11; id++) {
        expect(find.text('Нөмір$id'), findsOneWidget, reason: 'старт $id');
      }
      // Скамейки на холсте нет намеренно (решение 3 kickoff): пятнадцать
      // карточек на 360 точках делают фамилии нечитаемыми в превью.
      for (var id = 12; id <= 15; id++) {
        expect(find.text('Нөмір$id'), findsNothing, reason: 'скамейка $id');
      }
    });

    testWidgets('несёт повязки капитана и вице-капитана', (tester) async {
      await tester.pumpWidget(_wrap(_squadCard()));

      expect(find.text('К'), findsOneWidget);
      expect(find.text('ВК'), findsOneWidget);
    });

    testWidgets('тур и название команды — в шапке и подвале', (tester) async {
      await tester.pumpWidget(_wrap(_squadCard()));

      expect(find.text('QFL'), findsOneWidget);
      expect(find.text('25-тур'), findsOneWidget);
      expect(find.text('Менің командам'), findsOneWidget);
    });

    testWidgets('выключенный рубильник §5.2 оставляет на картинке монограммы', (
      tester,
    ) async {
      // Критерий приёмки этапа: `club_logos_enabled=false` обязан гасить
      // логотипы и на картинке, а не только на экранах (R7).
      await tester.pumpWidget(_wrap(_squadCard(), logosEnabled: false));

      expect(find.byType(ClubMonogram), findsNWidgets(11));
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('логотипы на холсте помечены как снимаемые', (tester) async {
      // Не косметика, а условие того, что клуб вообще попадёт в картинку: на
      // web `ClubLogo` по умолчанию рисует логотип HTML-элементом, а
      // платформенный слой в растр не входит
      // (`PlatformViewLayer.supportsRasterization()` = false,
      // `rendering/layer.dart:1018`) — клетка вышла бы пустой, и даже не
      // монограммой: виджет не отказывает, значит `errorBuilder` молчит.
      await tester.pumpWidget(_wrap(_squadCard()));

      final logos = tester.widgetList<ClubLogo>(find.byType(ClubLogo));
      expect(logos, hasLength(11));
      expect(logos.every((logo) => logo.isRasterized), isTrue);
    });

    testWidgets('включённый рубильник ставит на картинку логотипы', (
      tester,
    ) async {
      await tester.pumpWidget(_wrap(_squadCard()));

      expect(find.byType(Image), findsNWidgets(11));
    });

    testWidgets('без прайс-листа рисует фамилии, а не пустые квадраты', (
      tester,
    ) async {
      // `SquadPlayer` клуба не несёт вовсе — он приходит соединением с
      // прайс-листом. Пока тот не доехал, клуба на холсте нет, и место игрока
      // обязано остаться читаемым.
      await tester.pumpWidget(
        _wrap(
          SquadShareCard(
            layout: SquadLayout.of(_squad()),
            round: 25,
            teamName: 'Менің командам',
            catalog: PriceCatalog.empty,
          ),
        ),
      );

      expect(find.text('Нөмір11'), findsOneWidget);
      expect(find.byType(ClubMonogram), findsNothing);
      expect(tester.takeException(), isNull);
    });
  });

  testWidgets('линия из пяти помещается в холст, не переносясь и не вылезая', (
    tester,
  ) async {
    // Ради этого случая ширина места на холсте считается, а не задаётся:
    // пятеро по 68 точек в 312 не помещаются, и `Wrap` перенёс бы пятого на
    // свою строку — картинка показала бы схему, которой команда не играет.
    final wide = Squad(
      rows: [
        for (var id = 1; id <= 11; id++)
          SquadPlayer(
            player: PlayerShort(
              id: id,
              name: 'Ойыншы Нөмір$id',
              firstName: 'Ойыншы',
              lastName: 'Нөмір$id',
              position: switch (id) {
                1 => PositionEnum.gk,
                <= 6 => PositionEnum.def,
                <= 10 => PositionEnum.mid,
                _ => PositionEnum.fwd,
              },
              photoUrlAvatar: '',
            ),
            club: null,
            isStarter: true,
            benchOrder: null,
            isCaptain: false,
            isViceCaptain: false,
          ),
      ],
      isInherited: false,
    );

    await tester.pumpWidget(
      _wrap(
        SquadShareCard(
          layout: SquadLayout.of(wide),
          round: 25,
          teamName: 'Менің командам',
          catalog: _catalog(),
        ),
      ),
    );

    expect(tester.takeException(), isNull);
    for (var id = 2; id <= 6; id++) {
      expect(find.text('Нөмір$id'), findsOneWidget, reason: 'защитник $id');
    }
  });

  group('карточка итога тура', () {
    testWidgets('показывает итог, капитана и слагаемые', (tester) async {
      await tester.pumpWidget(
        _wrap(
          RoundShareCard(
            breakdown: RoundBreakdown.of(_points()),
            teamName: 'Менің командам',
          ),
        ),
      );

      expect(find.text('20'), findsOneWidget);
      // Подписи на казахском, с глифами ә ғ қ ң ө ұ ү һ і (§11).
      expect(find.text('Тур қорытындысы'), findsOneWidget);
      expect(find.text('Ойыншылар ұпайы'), findsOneWidget);
      expect(find.text('Капитан ×2'), findsOneWidget);
      expect(find.text('Капитан'), findsOneWidget);
      expect(find.text('Нөмір11'), findsOneWidget);
      expect(find.text('Трансферлер'), findsOneWidget);
      expect(find.text('Орын'), findsOneWidget);
    });

    testWidgets('сыгранная фишка стоит у итога, а не строкой без числа', (
      tester,
    ) async {
      await tester.pumpWidget(
        _wrap(
          RoundShareCard(
            breakdown: RoundBreakdown.of(_points(chip: 'tripleCaptain')),
            teamName: 'Менің командам',
          ),
        ),
      );

      expect(find.textContaining('Фишка:'), findsOneWidget);
    });
  });
}
