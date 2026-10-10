import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/features/matches/data/player_short_name.dart';
import 'package:qfl/features/matches/widgets/match_lineups.dart';
import 'package:qfl/l10n/app_l10n.dart';

import '../../support/fixtures.dart' as fixtures;

/// Составы двумя колонками (AC-6b.4): линии общими строками, фамилия в одну
/// строку с ужатием, на 360 dp без переполнения.
const _longName = 'Мухаметханов-Ибрагимовский А.';

MatchDetail _match() => MatchDetail.fromJson(
  fixtures.matchDetail(
    id: 1,
    players: [
      fixtures.matchPlayer(
        id: 1,
        name: 'Арман Қақпашы',
        firstName: 'Арман',
        lastName: 'Қақпашы',
        position: 'GK',
      ),
      fixtures.matchPlayer(
        id: 2,
        name: 'Ахмет Мухаметханов-Ибрагимовский',
        firstName: 'Ахмет',
        lastName: 'Мухаметханов-Ибрагимовский',
        position: 'DEF',
      ),
      fixtures.matchPlayer(
        id: 3,
        name: 'Бек Шабуылшы',
        firstName: 'Бек',
        lastName: 'Шабуылшы',
        position: 'FWD',
      ),
      fixtures.matchPlayer(
        id: 4,
        name: 'Дәулет Ауыстырушы',
        firstName: 'Дәулет',
        lastName: 'Ауыстырушы',
      ),
      fixtures.matchPlayer(
        id: 11,
        name: 'Ерлан Қонақ',
        firstName: 'Ерлан',
        lastName: 'Қонақ',
        position: 'GK',
      ),
      fixtures.matchPlayer(
        id: 12,
        name: 'Нұрлан Қорғаушы',
        firstName: 'Нұрлан',
        lastName: 'Қорғаушы',
        position: 'DEF',
      ),
      fixtures.matchPlayer(
        id: 13,
        name: 'Саят Екінші',
        firstName: 'Саят',
        lastName: 'Екінші',
      ),
    ],
    lineups: [
      fixtures.lineupSlot(
        id: 1,
        teamId: 1,
        playerId: 1,
        isStarter: true,
        position: 'GK',
        isCaptain: true,
      ),
      fixtures.lineupSlot(
        id: 2,
        teamId: 1,
        playerId: 2,
        isStarter: true,
        position: 'DEF',
      ),
      fixtures.lineupSlot(
        id: 3,
        teamId: 1,
        playerId: 3,
        isStarter: true,
        position: 'FWD',
      ),
      fixtures.lineupSlot(id: 4, teamId: 1, playerId: 4, isStarter: false),
      fixtures.lineupSlot(
        id: 5,
        teamId: 2,
        playerId: 11,
        isStarter: true,
        position: 'GK',
      ),
      fixtures.lineupSlot(
        id: 6,
        teamId: 2,
        playerId: 12,
        isStarter: true,
        position: 'DEF',
      ),
      fixtures.lineupSlot(
        id: 7,
        teamId: 2,
        playerId: 13,
        isStarter: true,
        position: 'DEF',
      ),
    ],
    events: [
      fixtures.matchEvent(
        id: 1,
        type: 'substitution',
        minute: 63,
        teamId: 1,
        playerId: 3,
        relatedPlayerId: 4,
        half: 2,
      ),
    ],
  ),
);

Widget _wrap(MatchDetail match, {double textScale = 1}) => MaterialApp(
  theme: AppTheme.dark,
  locale: const Locale('ru'),
  localizationsDelegates: AppL10n.localizationsDelegates,
  supportedLocales: AppL10n.supportedLocales,
  builder: (context, app) => MediaQuery(
    data: MediaQuery.of(
      context,
    ).copyWith(textScaler: TextScaler.linear(textScale)),
    child: app!,
  ),
  home: Scaffold(
    body: SingleChildScrollView(
      child: MatchLineups(
        homeTeam: match.homeTeam,
        awayTeam: match.awayTeam,
        home: lineupFor(match, MatchSide.home),
        away: lineupFor(match, MatchSide.away),
      ),
    ),
  ),
);

void main() {
  Future<void> phone(WidgetTester tester) async {
    tester.view.physicalSize = const Size(360, 800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
  }

  for (final scale in [1.0, 2.0]) {
    testWidgets('360 dp, кегль x$scale: длинная фамилия без переполнения', (
      tester,
    ) async {
      await phone(tester);
      await tester.pumpWidget(_wrap(_match(), textScale: scale));

      expect(tester.takeException(), isNull);
      // Фамилия одной строкой и ужата, а не перенесена по буквам.
      final name = find.text(_longName);
      expect(name, findsOneWidget);
      expect(
        find.ancestor(of: name, matching: find.byType(FittedBox)),
        findsOneWidget,
      );
      expect(tester.getSize(name).height, lessThan(30 * scale));
    });
  }

  testWidgets('колонки: хозяева слева, гости справа, линии общими строками', (
    tester,
  ) async {
    await phone(tester);
    await tester.pumpWidget(_wrap(_match()));

    // Обе колонки подписаны схемой, а тренеры стоят в шапке.
    expect(find.text('Схема'), findsNWidgets(2));
    expect(find.text('Ринат Әлиев'), findsOneWidget);
    expect(find.text('Андрей Карпович'), findsOneWidget);

    final home = tester.getTopLeft(find.text('Қақпашы А.'));
    final away = tester.getTopLeft(find.text('Қонақ Е.'));
    expect(home.dx, lessThan(away.dx));
    // Вратари на одной горизонтали: линия — общая строка.
    expect(home.dy, closeTo(away.dy, 6));

    // Шапка гостей прижата к правому краю, шапка хозяев — к левому.
    final screen = tester.getSize(find.byType(Scaffold)).width;
    expect(
      tester.getTopRight(find.text('Андрей Карпович')).dx,
      closeTo(screen - AppSpacing.lg, 1),
    );
    expect(
      tester.getTopLeft(find.text('Ринат Әлиев')).dx,
      closeTo(AppSpacing.lg, 1),
    );

    // Вторая строка защиты: у гостей два защитника, у хозяев один — клетка
    // хозяев пустая, строка не схлопывается.
    expect(find.text('Екінші С.'), findsOneWidget);
    // Запасной хозяев стоит с отметкой выхода и без пары у гостей.
    expect(find.text('Ауыстырушы Д.'), findsOneWidget);
    expect(find.byIcon(Icons.arrow_downward), findsOneWidget);
    expect(find.text('Капитан'), findsOneWidget);
  });

  testWidgets('гости зеркально: номер и имя у правого края колонки', (
    tester,
  ) async {
    await phone(tester);
    await tester.pumpWidget(_wrap(_match()));

    final screen = tester.getSize(find.byType(Scaffold)).width;
    const edge = AppSpacing.lg;
    for (final name in ['Қонақ Е.', 'Қорғаушы Н.']) {
      final cell = find.ancestor(
        of: find.text(name),
        matching: find.byType(InkWell),
      );
      final number = find.descendant(of: cell, matching: find.text('10'));
      // Номер — у правого края клетки, имя — левее него, выровнено вправо.
      expect(
        tester.getTopRight(number).dx,
        closeTo(screen - edge, 1),
        reason: name,
      );
      expect(
        tester.getTopRight(find.text(name)).dx,
        closeTo(screen - edge - AppSpacing.xl - AppSpacing.sm, 1),
        reason: name,
      );
    }

    // Хозяева не менялись: номер слева, имя за ним.
    final homeCell = find.ancestor(
      of: find.text('Қақпашы А.'),
      matching: find.byType(InkWell),
    );
    // Номер хозяев — по центру своей ячейки шириной `xl` у левого края.
    final homeNumber = tester.getRect(
      find.descendant(of: homeCell, matching: find.text('10')),
    );
    expect(homeNumber.left, greaterThanOrEqualTo(edge));
    expect(homeNumber.right, lessThanOrEqualTo(edge + AppSpacing.xl));
    expect(homeNumber.center.dx, closeTo(edge + AppSpacing.xl / 2, 1));
    expect(
      tester.getTopLeft(find.text('Қақпашы А.')).dx,
      closeTo(edge + AppSpacing.xl + AppSpacing.sm, 1),
    );
  });

  group('playerShortName', () {
    PlayerShort player({
      String first = '',
      String last = '',
      String name = '',
    }) => PlayerShort.fromJson(
      fixtures.matchPlayer(
        id: 1,
        name: name,
        firstName: first,
        lastName: last,
      ),
    );

    test('«Фамилия И.»', () {
      expect(
        playerShortName(player(first: 'Алишер', last: 'Жумаханов')),
        'Жумаханов А.',
      );
    });

    test('инициал — заглавной, даже если источник отдал имя строчными', () {
      expect(
        playerShortName(player(first: 'әлібек', last: 'Жумаханов')),
        'Жумаханов Ә.',
      );
    });

    test('пустое имя — одна фамилия', () {
      expect(playerShortName(player(last: 'Жумаханов')), 'Жумаханов');
    });

    test('пустая фамилия — полное имя', () {
      expect(
        playerShortName(player(first: 'Алишер', name: 'Алишер Ж.')),
        'Алишер Ж.',
      );
    });
  });

  testWidgets('у одной команды нет запасных — запасные у другой видны', (
    tester,
  ) async {
    await phone(tester);
    await tester.pumpWidget(_wrap(_match()));

    expect(find.text('Запасные'), findsOneWidget);
  });
}
