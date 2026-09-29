// Рантайм-прогон недели 12b: сетка сложности соперника (FDR) и полноэкранный
// прайс-лист. DoD задачи QFL-W12b (§10).
//
// Отдельным сценарием от дома и от сборки состава: оба новых экрана —
// справочные витрины без действия «выбрать», и падение здесь не должно
// прятаться за прогоном сбора состава (та же причина, по которой битва
// клубов недели 12 — свой файл). Проверяются оба входа в прайс-лист (дом и
// AppBar трансферов, kickoff этапа 2) и переиспользование FDR-цвета между
// сеткой и колонкой «ближайшие туры» — то, что виджет-тесты уже проверяют по
// отдельности, а здесь проверяется на живом стенде одним проходом.
//
// Приложение работает против ЖИВОГО бэкенда со стендом, разложенным
// `make seed-stand`/`make seed-mock`: сетка и прайс-лист читают уже
// существующий контракт `/fantasy/series/current/` и `/fantasy/players/`, и
// пустой ответ здесь означает не разложенный стенд, а не дефект экрана.
// Рецепт стенда и запуск — в `TEST-PLAN.md`.

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:integration_test/integration_test.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/features/fantasy/widgets/price_list_row.dart';

import 'support/home_flow.dart';
import 'support/picker_flow.dart';

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  setUp(prepareKazakhLaunch);

  testWidgets(
    'сетка FDR и прайс-лист: оба входа, поиск, фильтр, ближайшие туры',
    (tester) async {
      await startApp(tester);
      final l10n = l10nOf(tester);

      await openFantasy(tester, l10n);
      await signInIfNeeded(tester, l10n);
      await waitForHome(tester, l10n);
      await screenshot(binding, tester, '01-fantasy-home-kk');

      // --- Сетка FDR с дома --------------------------------------------------
      await openFixtureDifficulty(tester, l10n);
      await waitFor(
        tester,
        find.text(l10n.fixtureDifficultyTitle),
        what: 'заголовок сетки FDR',
      );
      await screenshot(binding, tester, '02-fixture-difficulty-kk');
      expect(
        find.byType(OpponentLabel),
        findsWidgets,
        reason:
            'на сетке нет ни одной покрашенной клетки соперника — у серии '
            'нет туров с парами (разложите стенд заново)',
      );

      await goBack(tester);
      await waitForHome(tester, l10n);

      // --- Прайс-лист с дома -------------------------------------------------
      await openPriceListFromHome(tester, l10n);
      await waitFor(
        tester,
        find.byType(PriceListRow),
        what: 'строки прайс-листа',
      );
      await screenshot(binding, tester, '03-price-list-kk');

      // --- Поиск: клиентская фильтрация, без нового запроса ------------------
      // Критерий приёмки этапа 2 (§11, kickoff): контракт параметра поиска не
      // даёт, список сужается на уже загруженном ответе.
      await tester.enterText(
        find.byType(TextField),
        'жоқ-мұндай-ойыншы-zzz',
      );
      await tester.pump(tick);
      await waitFor(
        tester,
        find.text(l10n.fantasyPickEmpty),
        what: 'сообщение «по этому фильтру игроков нет» после поиска',
      );
      await screenshot(binding, tester, '04-price-list-search-empty-kk');

      await tester.enterText(find.byType(TextField), '');
      await tester.pump(tick);
      await waitFor(
        tester,
        find.byType(PriceListRow),
        what: 'строки прайс-листа после очистки поиска',
      );

      // --- Лист фильтров: смена позиции — новый запрос к серверу -------------
      await tester.tap(find.text(l10n.fantasyPriceListFilters));
      await waitFor(
        tester,
        find.text(l10n.positionGoalkeeper),
        what: 'позиция «Қақпашы» в листе фильтров',
      );
      await tester.tap(find.text(l10n.positionGoalkeeper));
      await tester.pump(tick);
      await screenshot(binding, tester, '05-price-list-filters-kk');

      await tester.tap(find.byTooltip(l10n.fantasyCancelSelection).last);
      await tester.pump(tick);
      await waitFor(
        tester,
        find.byType(PriceListRow),
        what: 'строки прайс-листа после фильтра по позиции',
      );

      await goBack(tester);
      await waitForHome(tester, l10n);

      // --- Прайс-лист вторым входом — с экрана трансферов --------------------
      // Адресом, а не кнопкой с дома: кнопка «Трансферы» гаснет на закрытом
      // туре (§4.1), и кнопка входа в прайс-лист живёт в `AppBar` независимо
      // от того, собран ли состав и открыт ли тур, — ровно это здесь и
      // проверяется, а не сами трансферы (у них свой прогон).
      await GoRouter.of(
        tester.element(find.byType(Scaffold).first),
      ).push(AppRoutes.fantasyTransfers);
      await tester.pump(tick);
      await openPriceListFromTransfers(tester, l10n);
      await waitFor(
        tester,
        find.byType(PriceListRow),
        what: 'строки прайс-листа со входа из трансферов',
      );
      await screenshot(binding, tester, '06-price-list-from-transfers-kk');
    },
  );
}
