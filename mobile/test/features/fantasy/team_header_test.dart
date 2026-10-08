import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/features/fantasy/widgets/header_fact.dart';
import 'package:qfl/features/fantasy/widgets/team_header.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Остаток бесплатных трансферов в шапке «Моей команды» (этап 3a закрытого
/// теста): после сохранённого трансфера шапка показывала «1», хотя экран
/// трансферов уже говорил «0».

const _baseline = [1, 3, 4, 5, 6, 8, 9, 10, 11, 13, 14, 2, 7, 12, 15];

SquadPlayer _row(int id, {required bool starter, int? order}) => SquadPlayer(
  player: PlayerShort(
    id: id,
    name: 'Игрок Номер$id',
    firstName: 'Игрок',
    lastName: 'Номер$id',
    position: PositionEnum.mid,
    photoUrlAvatar: '',
  ),
  club: null,
  isStarter: starter,
  benchOrder: order,
  isCaptain: false,
  isViceCaptain: false,
);

MyTeam _team({required List<int> squad, ChipEnum? chip}) => MyTeam(
  id: 7,
  name: 'Alash',
  series: 1,
  budgetLeft: '0.3',
  chipsUsed: const {},
  round: FantasyRoundShort(
    id: 78,
    round: 2,
    deadlineAt: DateTime.now().add(const Duration(hours: 1)),
    fixtures: const [],
  ),
  squad: Squad(
    rows: [
      for (final id in squad.take(11)) _row(id, starter: true),
      for (final (index, id) in squad.skip(11).indexed)
        _row(id, starter: false, order: index + 1),
    ],
    isInherited: false,
  ),
  // Остаток на входе в тур — так его отдаёт сервер (`free_transfers_for`).
  freeTransfers: 1,
  transferBaseline: _baseline,
  chip: chip,
  emblemSymbol: EmblemSymbolEnum.shield,
  emblemColor: EmblemColorEnum.gold,
);

Future<String?> _transfersShown(WidgetTester tester, MyTeam team) async {
  // Отсчёт до дедлайна в шапке читает часы из провайдера.
  await tester.pumpWidget(
    ProviderScope(
      child: MaterialApp(
        theme: AppTheme.dark,
        locale: const Locale('kk'),
        localizationsDelegates: AppL10n.localizationsDelegates,
        supportedLocales: AppL10n.supportedLocales,
        home: Scaffold(
          body: TeamHeader(team: team, onDeadlinePassed: () {}),
        ),
      ),
    ),
  );
  final l10n = AppL10n.of(tester.element(find.byType(TeamHeader)));
  return tester
      .widgetList<HeaderFact>(find.byType(HeaderFact))
      .firstWhere((fact) => fact.label == l10n.fantasyTransfersLabel)
      .value;
}

void main() {
  testWidgets('без трансферов в туре — остаток на входе', (tester) async {
    expect(await _transfersShown(tester, _team(squad: _baseline)), '1');
  });

  testWidgets('после сохранённого трансфера — остаток после него', (
    tester,
  ) async {
    final squad = [..._baseline.take(14), 16];
    expect(await _transfersShown(tester, _team(squad: squad)), '0');
  });

  testWidgets('wildcard бесплатные не тратит', (tester) async {
    final squad = [..._baseline.take(14), 16];
    expect(
      await _transfersShown(
        tester,
        _team(squad: squad, chip: ChipEnum.wildcard),
      ),
      '1',
    );
  });
}
