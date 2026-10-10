import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/features/matches/widgets/match_lineups.dart';
import 'package:qfl/l10n/app_l10n.dart';

import '../../support/fixtures.dart' as fixtures;

/// Составы двумя колонками (AC-6b.4): линии общими строками, фамилия в одну
/// строку с ужатием, на 360 dp без переполнения.
const _longName = 'Мухаметханов-Ибрагимовский';

MatchDetail _match() => MatchDetail.fromJson(
  fixtures.matchDetail(
    id: 1,
    players: [
      fixtures.matchPlayer(id: 1, name: 'Қақпашы', position: 'GK'),
      fixtures.matchPlayer(id: 2, name: _longName, position: 'DEF'),
      fixtures.matchPlayer(id: 3, name: 'Шабуылшы', position: 'FWD'),
      fixtures.matchPlayer(id: 4, name: 'Ауыстырушы'),
      fixtures.matchPlayer(id: 11, name: 'Қонақ қақпашы', position: 'GK'),
      fixtures.matchPlayer(id: 12, name: 'Қонақ қорғаушы', position: 'DEF'),
      fixtures.matchPlayer(id: 13, name: 'Қонақ қорғаушы екінші'),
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

    final home = tester.getTopLeft(find.text('Қақпашы'));
    final away = tester.getTopLeft(find.text('Қонақ қақпашы'));
    expect(home.dx, lessThan(away.dx));
    // Вратари на одной горизонтали: линия — общая строка.
    expect(home.dy, closeTo(away.dy, 6));

    // Вторая строка защиты: у гостей два защитника, у хозяев один — клетка
    // хозяев пустая, строка не схлопывается.
    expect(find.text('Қонақ қорғаушы екінші'), findsOneWidget);
    // Запасной хозяев стоит с отметкой выхода и без пары у гостей.
    expect(find.text('Ауыстырушы'), findsOneWidget);
    expect(find.byIcon(Icons.arrow_downward), findsOneWidget);
    expect(find.text('Капитан'), findsOneWidget);
  });

  testWidgets('у одной команды нет запасных — запасные у другой видны', (
    tester,
  ) async {
    await phone(tester);
    await tester.pumpWidget(_wrap(_match()));

    expect(find.text('Запасные'), findsOneWidget);
  });
}
