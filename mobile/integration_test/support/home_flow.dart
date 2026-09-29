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

/// Открывает сетку сложности соперника (FDR) с дома — пункт списка «Ещё»
/// (неделя 12b, этап 1).
///
/// Пункт лежит ниже сгиба на телефонной высоте холста, поэтому прокрутка
/// нужна раньше тапа — та же грабля, что и у свободных мест поля
/// (`_scrollToSlot`), только для дома, а не для сбора состава.
Future<void> openFixtureDifficulty(WidgetTester tester, AppL10n l10n) async {
  await waitForHome(tester, l10n);
  await tester.scrollUntilVisible(
    find.text(l10n.fixtureDifficultyTitle),
    200,
  );
  await tester.tap(find.text(l10n.fixtureDifficultyTitle));
  await tester.pump(tick);
}

/// Открывает полноэкранный прайс-лист с дома — пункт списка «Ещё» рядом с
/// сеткой FDR (неделя 12b, этап 2).
Future<void> openPriceListFromHome(WidgetTester tester, AppL10n l10n) async {
  await waitForHome(tester, l10n);
  await tester.scrollUntilVisible(find.text(l10n.priceListTitle), 200);
  await tester.tap(find.text(l10n.priceListTitle));
  await tester.pump(tick);
}

/// Открывает прайс-лист вторым входом — кнопкой в AppBar экрана трансферов
/// (неделя 12b, этап 2: справочная витрина не привязана к сборке состава, и
/// вход в неё есть и там, где уже листают игроков).
Future<void> openPriceListFromTransfers(
  WidgetTester tester,
  AppL10n l10n,
) async {
  await waitFor(
    tester,
    find.byTooltip(l10n.priceListTitle),
    what: 'кнопка прайс-листа в AppBar трансферов',
  );
  await tester.tap(find.byTooltip(l10n.priceListTitle));
  await tester.pump(tick);
}
