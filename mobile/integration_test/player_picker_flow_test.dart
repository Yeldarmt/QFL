// Рантайм-прогон на устройстве: DoD недели 8 (§10), сценарий со связью.
//
// Зачем он есть. Критерий недели — «сценарий «открыть выбор игрока →
// отсортировать → собрать состав» проходит на Android-эмуляторе и
// iOS-симуляторе без падений». Виджет-тесты этого не показывают: они не знают
// ни живого бэкенда, ни настоящих шрифтов, ни платформенных каналов
// (`SharedPreferences`, защищённое хранилище), а именно на них приложение
// падает при старте. До этого прогон был помечен `[live: user-side]` — довести
// приложение до шита выбора руками, — и первым же решением этапа 7 стало
// сделать его повторяемым: тот же сценарий нужен на неделях 9–12.
//
// Приложение поднимается ЦЕЛИКОМ и работает против ЖИВОГО бэкенда: подменить
// сеть здесь значило бы проверять то же, что и виджет-тесты, только дороже.
// Рецепт запуска — в `TEST-PLAN.md`.
//
// Кеша витрины здесь нет намеренно: без сети до шита не добраться вовсе —
// «Моя команда» кеша не имеет, и фэнтези встаёт на отказе загрузки раньше
// (`checks/stage-7-dod.md` §4, вынесено заказчику). То, что проверяемо сегодня,
// закрыто виджет-тестом «прайс-лист не ответил — шит показывает кеш с плашкой»
// в `test/features/fantasy/player_pick_test.dart`.

import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:qfl/l10n/app_l10n.dart';

import 'support/picker_flow.dart';

/// Предел попыток на сборку состава.
///
/// Попытка не равна выбору: строка недоступного игрока не нажимается (бюджет,
/// три из одного клуба), и прогон переходит к следующей. Предел нужен затем,
/// чтобы прогон падал с внятной строкой, а не висел до таймаута драйвера.
const _attemptLimit = 60;

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  setUp(prepareKazakhLaunch);

  testWidgets('выбор игрока: открыть, отсортировать, собрать состав', (
    tester,
  ) async {
    await startApp(tester);
    final l10n = l10nOf(tester);

    await openFantasy(tester, l10n);
    await signInIfNeeded(tester, l10n);
    await createTeamIfNeeded(tester, l10n);

    // --- Открыть выбор игрока -------------------------------------------
    await openPicker(tester);
    await screenshot(binding, tester, '01-picker-kk');

    // --- Отсортировать ---------------------------------------------------
    // Порядок по форме проверяется отдельно от сборки: это единственное из
    // новых полей недели, по которому сервер сортирует числом, видимым в
    // строке, и разъезд «сортировали по форме, а порядок другой» виден только
    // глазами на живых данных.
    await sortBy(tester, l10n.fantasySortFormDesc);
    await screenshot(binding, tester, '02-picker-sorted-by-form-kk');

    // Разворот карточки — по шеврону, а не по строке (решение kickoff
    // этапа 6): тап по строке берёт игрока.
    // По тултипу, а не по иконке: `Icons.expand_more` в листе есть и у чипа
    // фильтра клуба, и он стоит выше — тап по «первой такой иконке» открывал
    // меню клубов вместо карточки игрока.
    await tester.tap(find.byTooltip(l10n.fantasyPickExpand).first);
    await waitFor(
      tester,
      find.byTooltip(l10n.fantasyPickCollapse),
      what: 'развёрнутая карточка игрока',
    );
    await screenshot(binding, tester, '03-player-card-kk');
    await tester.tap(find.byTooltip(l10n.fantasyPickCollapse).first);
    await waitGone(
      tester,
      find.byTooltip(l10n.fantasyPickCollapse),
      what: 'свёрнутая обратно карточка',
    );

    await closeSheet(tester);

    // --- Собрать состав --------------------------------------------------
    // Падение сборки снимается кадром: на устройстве приложение закрывается
    // вместе с прогоном, и «тап не попал» отлаживается только по картинке —
    // текст в причине не покажет, что именно перекрыло экран.
    try {
      await assembleSquad(tester, l10n);
    } on Object {
      await screenshot(binding, tester, '99-assembly-failure-kk');
      rethrow;
    }
    await screenshot(binding, tester, '04-squad-assembled-kk');

    // --- Повязки и сохранение --------------------------------------------
    await appointArmbands(tester, l10n);
    await tester.tap(find.text(l10n.fantasySave));
    await waitFor(
      tester,
      find.text(l10n.fantasySaved),
      what: 'подтверждение «состав сохранён» от бэкенда',
    );
    await screenshot(binding, tester, '05-squad-saved-kk');
  });
}

/// Собирает состав пятнадцатью выборами подряд.
Future<void> assembleSquad(WidgetTester tester, AppL10n l10n) async {
  var attempts = 0;
  while (filledSlots(tester) < squadSize) {
    expect(
      attempts++,
      lessThan(_attemptLimit),
      reason:
          'состав не собрался за $_attemptLimit попыток: '
          'заполнено ${filledSlots(tester)} из $squadSize',
    );
    await openPicker(tester);
    // Сначала дешёвые: бюджет §4.1 не резиновый, и на пятнадцатом месте
    // прогон упирался бы в отказ «не по карману» на каждой строке.
    await sortBy(tester, l10n.fantasySortPriceAsc);
    await pickFirstAvailable(tester);
  }
}
