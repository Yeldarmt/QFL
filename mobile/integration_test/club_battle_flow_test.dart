// Рантайм-прогон механик недели 12: DoD недели (§10).
//
// Отдельным сценарием от дома и от сборки состава: те два проверяют путь
// игрока к своему составу, а этот — три механики, которые к составу не
// относятся вовсе и живут за другими табами. Свести их в один прогон значило
// бы, что падение на доме прячет фазы и уровень.
//
// Приложение работает против ЖИВОГО бэкенда со стендом, разложенным
// `make seed-stand`: у встречи клубов есть счёт только после пересчёта двух
// сыгранных туров, а фаза попадает в ленту только начавшейся. Подменять это
// здесь значило бы проверять вёрстку вместо контракта. Рецепт стенда и
// запуск — в `TEST-PLAN.md`.

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:qfl/features/fantasy/widgets/club_battle_table.dart';
import 'package:qfl/features/fantasy/widgets/club_meeting_row.dart';
import 'package:qfl/features/leagues/widgets/phase_switch.dart';

import 'support/battle_flow.dart';
import 'support/picker_flow.dart';

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  setUp(prepareKazakhLaunch);

  testWidgets('битва клубов, фазы рейтинга и уровень аккаунта', (tester) async {
    await startApp(tester);
    final l10n = l10nOf(tester);

    await openLeagues(tester, l10n);
    await signInIfNeeded(tester, l10n);

    // --- Битва клубов -------------------------------------------------------
    await openClubBattle(tester, l10n);
    await screenshot(binding, tester, '01-club-battle-kk');

    // Встречи тура: проверяется наличие строк, а не счёта. Счёт зависит от
    // стенда, а вот пропавшие строки означают, что контракт не доехал.
    expect(
      find.byType(ClubMeetingRow),
      findsWidgets,
      reason:
          'на экране битвы нет ни одной встречи тура: у серии нет '
          'посчитанного тура со снимком болельщиков — разложите стенд '
          'заново (make seed-stand)',
    );
    expect(
      find.byType(ClubBattleTable),
      findsOneWidget,
      reason: 'нет таблицы серии: битва без неё показывает один тур из восьми',
    );

    // --- Фазы рейтинга ------------------------------------------------------
    await goBack(tester);
    await openGlobalLeague(tester, l10n);
    await screenshot(binding, tester, '02-league-whole-series-kk');

    // Лента открыта на «за всю серию» — это отсутствие фильтра, а не фаза, и
    // подписи краёв под ней быть не должно (решение kickoff этапа 4).
    expect(find.text(l10n.leaguePhaseWholeSeries), findsOneWidget);

    await selectPhase(tester, 1);
    await waitFor(
      tester,
      find.byType(PhaseSwitch),
      what: 'таблица лиги под выбранной фазой',
    );
    await screenshot(binding, tester, '03-league-phase-kk');

    // Края фазы номерами туров появляются вместе с выбором: без них имя месяца
    // не отвечает на единственный вопрос, который таблица фазы вызывает.
    expect(
      find.textContaining('–'),
      findsWidgets,
      reason: 'под лентой нет подписи «туры N–M»: фаза выбрана, а края скрыты',
    );

    // --- Уровень аккаунта ---------------------------------------------------
    await openProfile(tester, l10n);
    await waitFor(
      tester,
      find.textContaining(l10n.profileLevelPoints(0).split(' ').last),
      what: 'строка уровня в профиле',
    );
    await screenshot(binding, tester, '04-profile-level-kk');
  });
}
