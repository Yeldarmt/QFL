// Шаги дома фэнтези и трансферов: неделя 11.
//
// Дом стал корнем таба (этап 3), и прогон недель 8–9 упирался в это первым
// же шагом: за табом «Фэнтези» теперь не поле состава, а дом, и
// `createTeamIfNeeded` ждал бы карточек места там, где их нет. Переходы
// собраны здесь, а не переписаны по месту, ровно затем, чтобы следующая
// перестановка корня стоила одной правки.

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/l10n/app_l10n.dart';

import 'picker_flow.dart';

/// Ждёт дом фэнтези — корень таба с недели 11.
///
/// Ждётся ЛЮБАЯ из двух кнопок входа в состав: у команды с составом дом
/// показывает «выбрать состав», у аккаунта без команды — приглашение её
/// создать. Ведут они в одно место, и прогон не должен знать, какая из них
/// сейчас на экране: сценарий сборки состава начинается как раз с пустого
/// аккаунта, и ожидание одной только первой кнопки висело бы тридцать секунд
/// ровно на том пути, ради которого он написан. Та же развилка уже разобрана
/// в `test/support/fantasy_nav.dart` — здесь она повторена для прогона, где
/// строки берутся из живого словаря, а не зашиты.
Future<void> waitForHome(WidgetTester tester, AppL10n l10n) => waitFor(
  tester,
  _homeEntry(l10n),
  what: 'дом фэнтези (вход в состав)',
);

/// Кнопка входа в состав — та, что сейчас на доме.
Finder _homeEntry(AppL10n l10n) => find.byWidgetPredicate(
  (widget) =>
      widget is Text &&
      (widget.data == l10n.fantasyHomePickTeam ||
          widget.data == l10n.fantasyCreateTeamAction),
);

/// Открывает «Мою команду» с дома — единственный вход в состав.
Future<void> openMyTeam(WidgetTester tester, AppL10n l10n) async {
  await waitForHome(tester, l10n);
  await tester.tap(_homeEntry(l10n).first);
  await tester.pump(tick);
}

/// Открывает экран трансферов с дома.
Future<void> openTransfers(WidgetTester tester, AppL10n l10n) async {
  await waitForHome(tester, l10n);
  await tester.tap(find.text(l10n.transfersTitle));
  await waitFor(
    tester,
    find.byType(SquadField),
    what: 'поле на экране трансферов',
  );
}

/// Возвращается назад по стрелке в шапке.
///
/// По иконке, а не по системной кнопке: `flutter drive` на Android обходит
/// системную навигацию, и жест «назад» до приложения не доходит.
Future<void> goBack(WidgetTester tester) async {
  await tester.tap(find.byType(BackButton).first);
  await tester.pump(tick);
}
