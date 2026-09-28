// Шаги механик недели 12: битва клубов, фазы рейтинга, уровень аккаунта.
//
// Переходы собраны здесь по той же причине, что и шаги дома недели 11: битва
// и таблица лиги живут за одним табом, и перестановка входа стоит одной
// правки, а не трёх по месту.

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/features/leagues/widgets/phase_switch.dart';
import 'package:qfl/l10n/app_l10n.dart';

import 'picker_flow.dart';

/// Переходит на таб лиг.
Future<void> openLeagues(WidgetTester tester, AppL10n l10n) =>
    openTab(tester, l10n.navLeagues);

/// Открывает битву клубов с экрана лиг.
Future<void> openClubBattle(WidgetTester tester, AppL10n l10n) async {
  await waitFor(
    tester,
    find.text(l10n.clubBattleEntryBody),
    what: 'вход в битву клубов на экране лиг',
  );
  await tester.tap(find.text(l10n.clubBattleEntryBody));
  await waitFor(
    tester,
    find.text(l10n.clubBattleTable),
    what: 'таблица серии на экране битвы',
  );
}

/// Открывает общую лигу серии — ту, в которой состоят все команды.
Future<void> openGlobalLeague(WidgetTester tester, AppL10n l10n) async {
  await waitFor(
    tester,
    find.text(l10n.leagueKindGlobal),
    what: 'карточка общей лиги',
  );
  await tester.tap(find.text(l10n.leagueKindGlobal).first);
  await waitFor(
    tester,
    find.byType(PhaseSwitch),
    what: 'переключатель фаз над таблицей лиги',
  );
}

/// Выбирает фазу под номером [index] в ленте: 0 — «за всю серию».
///
/// По позиции, а не по имени месяца: имя зависит от того, в какие месяцы
/// попали туры стенда, и прогон, зашивший «Сәуір», пришлось бы править после
/// каждой пересборки календаря.
Future<void> selectPhase(WidgetTester tester, int index) async {
  final chips = find.descendant(
    of: find.byType(PhaseSwitch),
    matching: find.byType(ChoiceChip),
  );
  expect(
    chips,
    findsAtLeast(index + 1),
    reason:
        'в ленте меньше ${index + 1} позиций: у серии нет начавшихся фаз — '
        'разложите стенд заново (make seed-stand)',
  );
  await tester.tap(chips.at(index));
  await tester.pump(tick);
}

/// Переходит на таб профиля.
Future<void> openProfile(WidgetTester tester, AppL10n l10n) =>
    openTab(tester, l10n.navProfile);
