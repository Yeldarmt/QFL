// Рантайм-прогон дома фэнтези и трансферов: DoD недели 11 (§10).
//
// Зачем отдельным сценарием от сборки состава. Сборка проверяет путь нового
// пользователя — у него нет ни команды, ни очков, — а дом показывает ровно
// обратное: итоги подведённого тура, среднее и максимум по серии, отсчёт до
// следующего дедлайна и переход в трансферы. Свести их в один прогон значило
// бы проверять дом на состоянии, в котором показывать ему нечего.
//
// Приложение работает против ЖИВОГО бэкенда со стендом, разложенным
// `make seed-stand`: тройка «среднее — мои очки — максимум» появляется только
// после пересчёта сыгранного тура, и подменять её здесь значило бы проверять
// вёрстку вместо контракта. Рецепт стенда и запуск — в `TEST-PLAN.md`.

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:qfl/features/fantasy/widgets/header_fact.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';

import 'support/home_flow.dart';
import 'support/picker_flow.dart';

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  setUp(prepareKazakhLaunch);

  testWidgets(
    'дом: итоги тура, отсчёт до дедлайна, переход в трансферы и обратно',
    (
      tester,
    ) async {
      await startApp(tester);
      final l10n = l10nOf(tester);

      await openFantasy(tester, l10n);
      await signInIfNeeded(tester, l10n);
      await waitForHome(tester, l10n);
      await screenshot(binding, tester, '01-fantasy-home-kk');

      // --- Тройка тура ------------------------------------------------------
      // Три факта одной строкой — то, ради чего заводился контракт этапа 2.
      // Проверяется наличие всех трёх подписей, а не чисел: числа зависят от
      // стенда, а вот пропавшая подпись означает, что сводка не доехала.
      //
      // Сводка ждётся отдельно от самого дома: дом рисуется сразу, а тройка
      // приезжает своим запросом — проверка «сразу после дома» падала бы на
      // гонке, а не на дефекте (найдено первым же прогоном).
      await waitFor(
        tester,
        find.text(l10n.fantasyHomeAverage),
        what: 'сводка тура на доме',
      );
      for (final label in [
        l10n.fantasyHomeAverage,
        l10n.fantasyHomeMyPoints,
        l10n.fantasyHomeHighest,
      ]) {
        expect(
          find.descendant(
            of: find.byType(HeaderFact),
            matching: find.text(label),
          ),
          findsOneWidget,
          reason: 'на доме нет факта «$label»: сводка тура не доехала',
        );
      }

      // --- Отсчёт до дедлайна ----------------------------------------------
      // Стенд раскладывается со сдвигом календаря к «сейчас» (`--fresh`), и
      // пустой отсчёт здесь означает протухший стенд, а не дефект экрана.
      expect(
        find.text(l10n.fantasyDeadlineLabel),
        findsOneWidget,
        reason:
            'на доме нет блока дедлайна: у серии нет открытого тура — '
            'разложите стенд заново (make seed-stand)',
      );

      // --- Трансферы и обратно ---------------------------------------------
      await openTransfers(tester, l10n);
      await screenshot(binding, tester, '02-transfers-kk');
      expect(
        find.text(l10n.transfersCostLabel),
        findsOneWidget,
        reason: 'шапка трансферов не показывает цену правки',
      );

      await goBack(tester);
      await waitForHome(tester, l10n);
      await screenshot(binding, tester, '03-back-to-home-kk');

      // --- Состав по-прежнему открывается ------------------------------------
      // Дом — единственный вход в состав (решение user-review этапа 3), и
      // сломанная кнопка здесь означала бы, что своей команды человек не видит
      // вовсе.
      await openMyTeam(tester, l10n);
      await waitFor(
        tester,
        find.byType(SquadField),
        what: 'поле состава с дома',
      );
      await screenshot(binding, tester, '04-squad-from-home-kk');
    },
  );
}
