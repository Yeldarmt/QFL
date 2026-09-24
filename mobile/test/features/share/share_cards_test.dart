import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/club_kit.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
import 'package:qfl/core/widgets/team_emblem.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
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

/// Клуб серии с цветами формы: с этапа 4 недели 9 он приезжает в самой строке
/// состава, и холст берёт его оттуда же, откуда экран.
const _kairat = TeamShort(
  id: 1,
  name: 'Қайрат',
  nameRu: 'Кайрат',
  logoUrl: 'https://example.test/kairat.png',
  primaryColor: '#F5C04E',
  kitPrimaryColor: '#F5C04E',
  kitSecondaryColor: '#000000',
  kitImageUrl: 'https://example.test/kit-kairat.png',
);

/// Клуб справочника: из него холст берёт название соперника.
const _astana = Team(
  id: 2,
  name: 'Астана',
  nameRu: 'Астана',
  city: 'Астана',
  logoUrl: '',
  kitPrimaryColor: '#0EA5E9',
  kitSecondaryColor: '#FFFFFF',
  kitImageUrl: '',
  stadium: null,
  shortName: 'АСТ',
);

/// Тур, в котором «Кайрат» играет в гостях у «Астаны».
final _opponents = RoundOpponents.of(
  fixtures: const [
    RoundFixture(
      id: 1,
      home: 2,
      away: 1,
      homeDifficulty: null,
      awayDifficulty: null,
    ),
  ],
  clubs: const [_astana],
);

/// Сдвоенный тур: «Кайрат» играет с «Астаной» дважды — дома и в гостях.
///
/// Самый высокий случай карточки: соперников двое, и второй переносится под
/// первого. Холст обязан выдержать именно его — он и решал судьбу строки
/// соперника на этапах 3 и 4.
final _doubleOpponents = RoundOpponents.of(
  fixtures: const [
    RoundFixture(
      id: 1,
      home: 2,
      away: 1,
      homeDifficulty: null,
      awayDifficulty: null,
    ),
    RoundFixture(
      id: 2,
      home: 1,
      away: 2,
      homeDifficulty: null,
      awayDifficulty: null,
    ),
  ],
  clubs: const [_astana],
);

SquadPlayer _row(int id, {required bool starter, int? benchOrder}) =>
    SquadPlayer(
      player: _player(id),
      club: _kairat,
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

RoundPoints _points({int? total = 20, String? chip}) => RoundPoints(
  round: FantasyRoundShort(
    id: 78,
    round: 25,
    deadlineAt: DateTime.utc(2026, 9, 8, 12),
    status: FantasyRoundStatusEnum.valueFinal,
    fixtures: const [],
  ),
  team: const TeamRef(
    id: 7,
    name: 'Менің командам',
    emblemSymbol: EmblemSymbolEnum.leopard,
    emblemColor: EmblemColorEnum.teal,
  ),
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
Widget _wrap(
  Widget card, {
  bool photosEnabled = true,
  bool kitsEnabled = true,
}) => ProviderScope(
  // Рубильник форм и фото, но не логотипов: логотипов на холсте больше нет —
  // клуб виден формой (решение 3 kickoff этапа 5 недели 9). Фото осталось у
  // карточки итога тура: с карточки состава оно ушло (этап 3 недели 10).
  overrides: [
    playerPhotosEnabledProvider.overrideWithValue(photosEnabled),
    clubKitImagesEnabledProvider.overrideWithValue(kitsEnabled),
  ],
  child: MaterialApp(
    theme: AppTheme.dark,
    locale: const Locale('kk'),
    localizationsDelegates: AppL10n.localizationsDelegates,
    supportedLocales: AppL10n.supportedLocales,
    home: Center(
      child: SizedBox.fromSize(size: shareCardSize, child: card),
    ),
  ),
);

Widget _squadCard({RoundOpponents? opponents}) => SquadShareCard(
  layout: SquadLayout.of(_squad()),
  round: 25,
  opponents: opponents ?? RoundOpponents.empty,
  teamName: 'Менің командам',
  emblemSymbol: EmblemSymbolEnum.leopard,
  emblemColor: EmblemColorEnum.teal,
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

    testWidgets('эмблема команды стоит у названия', (tester) async {
      // Критерий приёмки этапа 6 недели 9: эмблема видна и на карточке
      // шеринга. Ждать её, в отличие от фото, не нужно — она рисуется двумя
      // кодами, поэтому в растр входит всегда.
      await tester.pumpWidget(_wrap(_squadCard()));

      expect(find.byType(TeamEmblem), findsOneWidget);
      expect(find.byIcon(Icons.pets), findsOneWidget);
    });

    testWidgets('клуб виден цветом формы, а не логотипом', (tester) async {
      // Логотип с холста ушёл вместе с соединением с прайс-листом (решение 3
      // kickoff этапа 5 недели 9): клуб теперь читается заливкой карточки —
      // тем же способом, что на экране команды.
      await tester.pumpWidget(_wrap(_squadCard()));

      expect(find.byType(ClubLogo), findsNothing);
      expect(find.byType(ClubMonogram), findsNothing);
      final fills = tester
          .widgetList<Container>(find.byType(Container))
          .where((box) => box.color == const Color(0xFFF5C04E));
      expect(fills, hasLength(11), reason: 'по заливке на каждого стартового');
    });

    testWidgets('выключённые формы гаснут и на картинке', (tester) async {
      // Тот же критерий, что был у логотипов §5.2 (R7): рубильник обязан
      // действовать и на картинке, иначе выключённый на экранах рендер формы
      // — со спонсорами и букмекером на груди — ушёл бы в мессенджер.
      await tester.pumpWidget(_wrap(_squadCard(), kitsEnabled: false));

      expect(find.byType(Image), findsNothing);
      // Карточка при этом не пустеет: место формы заливается её цветом.
      expect(find.byType(ClubKit), findsNWidgets(11));
    });

    testWidgets('форма на холсте помечена как снимаемая', (tester) async {
      // Не косметика, а условие того, что футболка вообще попадёт в картинку:
      // на web `ClubKit` по умолчанию рисует картинку HTML-элементом, а
      // платформенный слой в растр не входит
      // (`PlatformViewLayer.supportsRasterization()` = false,
      // `rendering/layer.dart:1018`) — клетка вышла бы пустой, и даже не
      // заливкой: виджет не отказывает, значит `errorBuilder` молчит.
      await tester.pumpWidget(_wrap(_squadCard()));

      final kits = tester.widgetList<ClubKit>(find.byType(ClubKit));
      expect(kits, hasLength(11));
      expect(kits.every((kit) => kit.isRasterized), isTrue);
    });

    testWidgets('соперник тура вернулся на холст и не ломает его', (
      tester,
    ) async {
      // Перемер этапа 4 недели 10. На этапе 3 строка соперника переполняла
      // холст на 48 точек, и её убрали; повязки тогда стояли строкой под
      // отделкой. Они уехали в угол плитки — строка ушла целиком, и с ней
      // переполнение упало до 4,2 точки, а с ужатыми до нуля вертикальными
      // полями компактной карточки исчезло совсем.
      await tester.pumpWidget(_wrap(_squadCard(opponents: _opponents)));

      expect(tester.takeException(), isNull);
      expect(find.text('АСТ (Қ)'), findsNWidgets(11));
      expect(find.byType(ClubKit), findsNWidgets(11));
    });

    testWidgets('сдвоенный тур холст не подписывает и не ломает', (
      tester,
    ) async {
      // Тот самый случай, ради которого строку и не возвращали на этапе 3: в
      // сдвоенном туре соперников двое, второй переносится под первого и
      // добавляет 28 точек, которых на холсте нет. Холст обходится без
      // подписи — показать один матч из двух значило бы соврать о туре.
      await tester.pumpWidget(_wrap(_squadCard(opponents: _doubleOpponents)));

      expect(tester.takeException(), isNull);
      expect(find.text('АСТ (Қ)'), findsNothing);
      expect(find.text('АСТ (Ү)'), findsNothing);
      // Форма и фамилии при этом на месте: холст не потерял ничего, кроме
      // строки, которая в него не помещается.
      expect(find.byType(ClubKit), findsNWidgets(11));
      expect(find.text('Нөмір11'), findsOneWidget);
    });

    testWidgets('игрок без клуба остаётся читаемым, а не пустым местом', (
      tester,
    ) async {
      // Законный случай: клуб серии пуст у игрока, которого справочник оставил
      // без клуба (`PlayerPrice.club` — `null`, этап 4).
      final orphan = Squad(
        rows: [
          for (var id = 1; id <= 11; id++)
            SquadPlayer(
              player: _player(id),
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
            layout: SquadLayout.of(orphan),
            round: 25,
            teamName: 'Менің командам',
            emblemSymbol: EmblemSymbolEnum.leopard,
            emblemColor: EmblemColorEnum.teal,
          ),
        ),
      );

      expect(find.text('Нөмір11'), findsOneWidget);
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
          emblemSymbol: EmblemSymbolEnum.leopard,
          emblemColor: EmblemColorEnum.teal,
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
            emblemSymbol: EmblemSymbolEnum.leopard,
            emblemColor: EmblemColorEnum.teal,
          ),
        ),
      );

      expect(find.text('20'), findsOneWidget);
      // Подписи на казахском, с глифами ә ғ қ ң ө ұ ү һ і (§11).
      expect(find.text('Тур қорытындысы'), findsOneWidget);
      expect(find.text('Ойыншылар ұпайы'), findsOneWidget);
      expect(find.text('Капитан ×2'), findsOneWidget);
      // Эмблема — на обеих карточках: рамка у них общая ровно ради
      // узнаваемости, и знак команды на одной из двух разошёлся бы с другой.
      expect(find.byType(TeamEmblem), findsOneWidget);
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
            emblemSymbol: EmblemSymbolEnum.leopard,
            emblemColor: EmblemColorEnum.teal,
          ),
        ),
      );

      expect(find.textContaining('Фишка:'), findsOneWidget);
    });
  });
}
