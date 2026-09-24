// Рантайм-прогон на устройстве: DoD недель 8 и 9 (§10), сценарий со связью.
//
// Неделя 9 достроила сценарий с конца: собранный состав теперь смотрят на
// поле, меняют команде эмблему и делятся картинкой — это её критерий приёмки
// («собрать состав → посмотреть команду → сменить эмблему → поделиться»), и
// ровно эти три шага показываются на демо №1. Шаги недели 9 лежат в
// `support/team_flow.dart`, путь до шита выбора — там же, где был.
//
// Зачем он есть. Критерий недели 8 — «сценарий «открыть выбор игрока →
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
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/l10n/app_l10n.dart';

import 'support/home_flow.dart';
import 'support/picker_flow.dart';
import 'support/team_flow.dart';

/// Предел попыток на сборку состава.
///
/// Попытка не равна выбору: строка недоступного игрока не нажимается (бюджет,
/// три из одного клуба), и прогон переходит к следующей. Предел нужен затем,
/// чтобы прогон падал с внятной строкой, а не висел до таймаута драйвера.
const _attemptLimit = 60;

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  setUp(prepareKazakhLaunch);

  testWidgets(
      'состав: открыть выбор, собрать, посмотреть команду, сменить эмблему, '
      'поделиться', (tester) async {
    await startApp(tester);
    final l10n = l10nOf(tester);

    await openFantasy(tester, l10n);
    await signInIfNeeded(tester, l10n);
    // Корень таба — дом (этап 3 недели 11), состав открывается с него.
    await openMyTeam(tester, l10n);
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
    // Плашка ждётся не только появившейся, но и ушедшей: она висит над нижним
    // краем экрана и перекрывает кнопку в листе выбора эмблемы — прогон тапал
    // в неё и не понимал, почему эмблема не сохраняется. Человек упирается в
    // то же самое, только пережидает эти несколько секунд не задумываясь.
    await waitGone(
      tester,
      find.text(l10n.fantasySaved),
      what: 'ушедшая плашка «состав сохранён»',
    );

    // --- Посмотреть команду ----------------------------------------------
    // Сохранённый состав — это уже не сбор, а поле команды: экран подменяет
    // `AssemblyField` на `SquadField` сам, и ждать надо именно его. Кадр
    // отсюда — главный кадр демо: на нём видны фото, форма клубов и эмблема.
    await waitFor(
      tester,
      find.byType(SquadField),
      what: 'поле собранного состава вместо экрана сбора',
    );
    await screenshot(binding, tester, '06-squad-field-kk');

    // --- Сменить эмблему --------------------------------------------------
    // Первый вызов `PATCH /my-team/` из приложения за всю его жизнь: точка
    // живёт с недели 5, а экрана правки команды не было вовсе (kickoff
    // этапа 6). Виджет-тесты её закрывают, но платформенных каналов не знают.
    final chosen = await changeEmblem(tester, l10n);
    await screenshot(binding, tester, '07-emblem-changed-kk');
    expect(
      currentEmblem(tester).symbol,
      chosen.symbol,
      reason: 'шапка команды осталась со старым символом эмблемы',
    );
    expect(
      currentEmblem(tester).color,
      chosen.color,
      reason: 'шапка команды осталась со старым цветом эмблемы',
    );

    // --- Поделиться -------------------------------------------------------
    final shared = await captureShare(
      tester,
      () => tester.tap(find.byTooltip(l10n.shareAction)),
    );

    expect(
      find.text(l10n.shareFailed),
      findsNothing,
      reason: 'приложение не смогло собрать карточку шеринга',
    );
    expect(shared, isNotNull, reason: 'системный лист шеринга не открывался');
    expect(shared!.mimeType, 'image/png');
    expect(
      shared.path,
      endsWith('.png'),
      reason: 'принимающее приложение подписывает вложение именем файла',
    );
    // Пустой или обрезанный PNG на экране выглядит так же, как несобранная
    // карточка, — поэтому проверяется размер, а не факт вызова канала.
    expect(
      shared.bytes,
      greaterThan(1024),
      reason: 'в лист ушёл PNG размером ${shared.bytes} байт — это не карточка',
    );
    await screenshot(binding, tester, '08-shared-kk');

    // --- Логотипы клубов --------------------------------------------------
    // На поле их нет по решению этапа 5: клуб виден цветом формы, а логотип
    // остался там, где клуб называют, — в расписании и таблице. Критерий
    // недели требует, чтобы на стенде логотип было ВИДНО, поэтому прогон
    // доходит до экрана, где он есть, и убеждается, что это картинка, а не
    // монограмма: монограмма означает разом «логотипа нет», «логотипы
    // выключены» и «картинка не загрузилась».
    await openTab(tester, l10n.navMatches);
    await waitFor(
      tester,
      find.byType(ClubLogo),
      what: 'клубы в расписании матчей',
    );
    await waitGone(
      tester,
      find.descendant(
        of: find.byType(ClubLogo),
        matching: find.byType(ClubMonogram),
      ),
      what:
          'монограммы вместо логотипов: на стенде логотип есть у всех 16 '
          'клубов, значит ни один не загрузился',
    );
    await screenshot(binding, tester, '09-matches-logos-kk');
  });
}

/// Собирает состав пятнадцатью выборами подряд.
Future<void> assembleSquad(WidgetTester tester, AppL10n l10n) async {
  var attempts = 0;
  while (isAssembling(tester) && filledSlots(tester) < squadSize) {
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
