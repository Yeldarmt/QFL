// Шаги рантайм-прогона недели 8: путь до шита выбора игрока и обратно.
//
// Отдельным файлом от сценария, а не внутри него: на неделях 9–12 к тому же
// пути добавятся свои прогоны, и путь «таб → вход → команда → место на поле»
// должен быть один на всех, иначе второй сценарий однажды поедет к другому
// экрану.
//
// Ожидания здесь построены на опросе финдера (`waitFor`), а НЕ на
// `pumpAndSettle` с большой длительностью: её первый аргумент — интервал между
// кадрами, а не таймаут, и ожидание сети им не выражается вовсе. Хуже того,
// `pumpAndSettle` не возвращается, пока на экране крутится
// `CircularProgressIndicator`: он планирует кадры бесконечно, то есть ровно на
// загрузке прайс-листа прогон висел бы до десятиминутного таймаута.

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:qfl/features/fantasy/widgets/assembly_field.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/l10n/app_l10n.dart';
import 'package:qfl/main.dart' as app;
import 'package:shared_preferences/shared_preferences.dart';

// `main()` приложения не возвращает Future и запускается ради побочного
// эффекта — `runApp`. Ждать его нельзя: он не завершится до конца прогона.
// ignore_for_file: unawaited_futures

/// Телефон и код тестового входа (`QFL_SMS_TEST_CODES` на стороне бэкенда).
///
/// Через `--dart-define`, а не файлом в репозитории: это рабочий вход в
/// аккаунт (§11).
const phone = String.fromEnvironment('QFL_E2E_PHONE');
const code = String.fromEnvironment('QFL_E2E_CODE');

/// Сколько мест в составе (§4.1).
const squadSize = 15;

/// Сколько ждать ответа живого бэкенда.
const _networkWait = Duration(seconds: 30);

/// Шаг опроса: пять кадров в секунду.
const _tick = Duration(milliseconds: 200);

/// Ждёт, пока [finder] что-нибудь найдёт.
///
/// Падает с внятной строкой, а не по таймауту драйвера: «не дождались
/// состава» отлаживается, «прогон умер через десять минут» — нет.
Future<void> waitFor(
  WidgetTester tester,
  Finder finder, {
  required String what,
  Duration timeout = _networkWait,
}) async {
  final deadline = DateTime.now().add(timeout);
  while (DateTime.now().isBefore(deadline)) {
    await tester.pump(_tick);
    if (finder.evaluate().isNotEmpty) return;
  }
  fail('за ${timeout.inSeconds} с не появилось: $what');
}

/// Ждёт, пока [finder] перестанет что-либо находить.
Future<void> waitGone(
  WidgetTester tester,
  Finder finder, {
  required String what,
  Duration timeout = _networkWait,
}) async {
  final deadline = DateTime.now().add(timeout);
  while (DateTime.now().isBefore(deadline)) {
    await tester.pump(_tick);
    if (finder.evaluate().isEmpty) return;
  }
  fail('за ${timeout.inSeconds} с не исчезло: $what');
}

/// Поверхность Android уже переведена в картинку — снимать можно.
///
/// Флагом, а не повторным вызовом: `convertFlutterSurfaceToImage` падает
/// assert'ом на второй вызов, а снимков за прогон шесть.
bool _surfaceReady = false;

/// Снимает кадр, подготовив к этому поверхность.
///
/// На Android снимок берётся только с поверхности, переведённой в картинку, —
/// без этого `takeScreenshot` падает `StateError`. На остальных платформах
/// подготовка ничего не делает, поэтому платформа здесь не проверяется: это
/// сделано внутри самого пакета.
Future<void> screenshot(
  IntegrationTestWidgetsFlutterBinding binding,
  WidgetTester tester,
  String name,
) async {
  if (!_surfaceReady) {
    await binding.convertFlutterSurfaceToImage();
    _surfaceReady = true;
  }
  await tester.pump(_tick);
  await binding.takeScreenshot(name);
}

/// Готовит хранилище так, чтобы прогон шёл на казахском.
///
/// Язык задаётся ДО старта приложения, а не тапами по настройкам: на нём
/// снимаются кадры отчёта (решение kickoff этапа 7) и на нём же самая тесная
/// вёрстка — три переполнения этапа 6 нашлись именно на казахских подписях.
/// Отметка «язык спрашивали» снимает первый экран выбора языка: к
/// проверяемому сценарию он не относится.
Future<void> prepareKazakhLaunch() async {
  // Поверхность возвращает себе обычный вид `tearDown`'ом пакета после каждого
  // теста, поэтому флаг снимается вместе с ней.
  _surfaceReady = false;
  final prefs = await SharedPreferences.getInstance();
  await prefs.setString('settings.language', 'kk');
  await prefs.setBool('settings.language_prompt_seen', true);
}

/// Поднимает приложение и ждёт навигационной оболочки.
Future<void> startApp(WidgetTester tester) async {
  app.main();
  await waitFor(
    tester,
    find.byType(NavigationBar),
    what: 'навигация приложения (приложение не стартовало)',
  );
}

/// Строки интерфейса живого приложения — на языке, с которым оно запустилось.
AppL10n l10nOf(WidgetTester tester) =>
    AppL10n.of(tester.element(find.byType(Navigator).first));

/// Переходит на таб фэнтези.
Future<void> openFantasy(WidgetTester tester, AppL10n l10n) async {
  await tester.tap(
    find.descendant(
      of: find.byType(NavigationBar),
      matching: find.text(l10n.navFantasy),
    ),
  );
  await tester.pump(_tick);
}

/// Входит в аккаунт, если приложение открылось гостем.
///
/// Прошлый прогон оставляет сессию в защищённом хранилище, поэтому вход —
/// ветка, а не шаг: требовать его всегда значило бы падать на втором запуске.
///
/// Кнопки берутся по типу внутри своего шага, а не по надписи: «Кіру» на
/// казахском подписаны и вход из-под гостя, и отправка кода — тап по тексту
/// оказался неоднозначным, и прогон падал на первом же экране.
Future<void> signInIfNeeded(WidgetTester tester, AppL10n l10n) async {
  await tester.pump(_tick);
  if (find.text(l10n.accountRequiredTitle).evaluate().isEmpty) return;

  expect(
    phone.isNotEmpty && code.isNotEmpty,
    isTrue,
    reason:
        'приложение открылось гостем, а QFL_E2E_PHONE/QFL_E2E_CODE не заданы: '
        'передай их через --dart-define (см. TEST-PLAN.md)',
  );

  await tester.tap(find.byType(FilledButton));
  final phoneStep = find.byKey(const ValueKey('phone'));
  await waitFor(tester, phoneStep, what: 'шаг ввода телефона');

  await tester.enterText(
    find.descendant(of: phoneStep, matching: find.byType(TextField)),
    phone,
  );
  await tester.pump(_tick);
  await tester.tap(
    find.descendant(of: phoneStep, matching: find.byType(FilledButton)),
  );

  final codeStep = find.byKey(const ValueKey('code'));
  await waitForOrReport(
    tester,
    codeStep,
    what: 'шаг ввода кода из SMS',
  );
  await tester.enterText(
    find.descendant(of: codeStep, matching: find.byType(TextField)),
    code,
  );
  await tester.pump(_tick);
  await tester.tap(
    find.descendant(of: codeStep, matching: find.byType(FilledButton)),
  );

  await waitGone(tester, codeStep, what: 'экран входа (код не принят)');
}

/// Создаёт фэнтези-команду, если у аккаунта её ещё нет.
Future<void> createTeamIfNeeded(WidgetTester tester, AppL10n l10n) async {
  final create = find.text(l10n.fantasyCreateTeamAction);
  // Ждём любой из двух исходов: у аккаунта либо уже есть команда (поле
  // состава), либо её надо создать (форма).
  final deadline = DateTime.now().add(_networkWait);
  while (DateTime.now().isBefore(deadline)) {
    await tester.pump(_tick);
    if (find.byType(SquadSlot).evaluate().isNotEmpty) break;
    if (create.evaluate().isNotEmpty) break;
  }
  if (create.evaluate().isEmpty) {
    expect(
      find.byType(SquadSlot),
      findsWidgets,
      reason: 'фэнтези открылось ни полем состава, ни формой создания команды',
    );
    return;
  }

  await tester.enterText(find.byType(TextField).first, 'QFL E2E');
  await tester.pump(_tick);
  await tester.tap(create);
  await waitFor(
    tester,
    find.byType(SquadSlot),
    what: 'поле состава после создания команды',
  );
}

/// Строки открытого листа выбора.
Finder sheetRows() => find.descendant(
  of: find.byType(DraggableScrollableSheet),
  matching: find.byType(ListTile),
);

/// Ждёт, пока в открытом листе появятся строки прайс-листа.
Future<void> waitForRows(WidgetTester tester) =>
    waitFor(tester, sheetRows(), what: 'строки прайс-листа в листе выбора');

/// Открывает прайс-лист тапом по месту на поле.
///
/// Свободному, пока такие есть: на собранном составе прайс-лист открывается
/// заменой, и место занятого игрока годится ровно так же.
Future<void> openPicker(WidgetTester tester) async {
  final empty = find.byWidgetPredicate(
    (widget) => widget is SquadSlot && widget.player == null,
  );
  expect(
    empty,
    findsWidgets,
    reason:
        'свободных мест на поле нет: состав аккаунта уже собран. Сценарий '
        'проверяет СБОР состава, а у собранного прайс-лист открывается заменой '
        'через панель выбранного игрока — это другой путь. Очисти состав на '
        'стенде перед прогоном (рецепт в TEST-PLAN.md). '
        '${screenState(tester)}',
  );
  final state = screenState(tester);
  await tester.tap(empty.first);
  await waitFor(
    tester,
    find.byType(DraggableScrollableSheet),
    what: 'лист выбора игрока — на экране было: $state',
  );
  await waitForRows(tester);
}

/// Ждёт [finder], а не дождавшись — падает, показав, что стоит на экране.
///
/// Нужна там, где ответ приходит от живого бэкенда: отказ он объясняет
/// текстом под полем (§11 — `fields` отдаются готовой строкой), и без этого
/// текста «шаг не появился» отлаживается только вторым прогоном.
Future<void> waitForOrReport(
  WidgetTester tester,
  Finder finder, {
  required String what,
  Duration timeout = _networkWait,
}) async {
  final deadline = DateTime.now().add(timeout);
  while (DateTime.now().isBefore(deadline)) {
    await tester.pump(_tick);
    if (finder.evaluate().isNotEmpty) return;
  }
  fail('за ${timeout.inSeconds} с не появилось: $what; '
      'на экране: ${visibleTexts(tester)}');
}

/// Все надписи, которые сейчас на экране, — для причины упавшей проверки.
String visibleTexts(WidgetTester tester) => tester
    .widgetList<Text>(find.byType(Text))
    .map((text) => text.data ?? '')
    .where((data) => data.isNotEmpty)
    .join(' | ');

/// Что сейчас на экране — строкой для причины упавшей проверки.
///
/// Без неё «лист не открылся» приходится отлаживать вторым прогоном: на
/// эмуляторе приложение закрывается вместе с прогоном, и посмотреть, на каком
/// экране он стоял, уже нечем.
String screenState(WidgetTester tester) {
  final slots = tester.widgetList<SquadSlot>(find.byType(SquadSlot)).toList();
  return 'мест ${slots.length}, из них пустых '
      '${slots.where((slot) => slot.player == null).length}; '
      'сбор состава: ${find.byType(AssemblyField).evaluate().length}, '
      'поле состава: ${find.byType(SquadField).evaluate().length}';
}

/// Меняет порядок списка через меню сортировки.
///
/// Меню закрывается ЯВНЫМ ожиданием, а не «наверное, успело»: пока оверлей
/// `MenuAnchor` на экране, он перехватывает любой следующий тап — и прогон
/// закрывал листом меню вместо кнопки, а падал уже на другом шаге.
Future<void> sortBy(WidgetTester tester, String label) async {
  await tester.tap(find.byIcon(Icons.swap_vert));
  final menu = find.byType(MenuItemButton);
  await waitFor(tester, menu, what: 'меню сортировки');
  await tester.tap(find.text(label).last);
  await waitGone(tester, menu, what: 'закрытое меню сортировки');
  await waitForRows(tester);
}

/// Сколько экранов прокручивает прогон в поисках игрока, которого можно взять.
///
/// Отказы идут плотной группой сверху: список отсортирован «сначала дешёвые», а
/// дешевле всех как раз те, кто уже в составе, — и на четвёртом защитнике
/// первые строки отказывают все до единой («в составе», «больше трёх из одного
/// клуба»). Без прокрутки прогон упирался бы в них и добирал попытки впустую.
const _scrollLimit = 8;

/// Берёт первого игрока, которого модель состава разрешает взять.
///
/// Недоступная строка остаётся в списке, но не нажимается вовсе (`onTap` у неё
/// пуст), поэтому строки не перебираются тапами «а вдруг»: доступность видна в
/// самой плитке (`ListTile.enabled`), и прогон тапает только по разрешённым.
/// Перебор тапами давал `warnIfMissed` на каждой строке и прятал настоящую
/// причину — что подходящих строк на экране нет и надо листать.
Future<void> pickFirstAvailable(WidgetTester tester) async {
  for (var scrolled = 0; scrolled <= _scrollLimit; scrolled++) {
    final rows = sheetRows();
    final tiles = tester.widgetList<ListTile>(rows).toList();
    for (var index = 0; index < tiles.length; index++) {
      if (!tiles[index].enabled) continue;
      await tester.tap(rows.at(index));
      await tester.pump(_tick);
      await tester.pump(_tick);
      if (find.byType(DraggableScrollableSheet).evaluate().isEmpty) return;
    }
    await tester.drag(rows.first, const Offset(0, -400));
    await tester.pump(_tick);
    await tester.pump(_tick);
  }
  fail('в листе не нашлось ни одного игрока, которого можно взять');
}

/// Закрывает открытый лист выбора.
Future<void> closeSheet(WidgetTester tester) async {
  final sheet = find.byType(DraggableScrollableSheet);
  if (sheet.evaluate().isEmpty) return;
  await tester.tap(find.byIcon(Icons.close).last);
  await tester.pump(_tick);
  await tester.pump(_tick);
  if (sheet.evaluate().isEmpty) return;
  // Крестик не сработал — лист снимается роутером. Так прогон не встаёт из-за
  // того, что кнопку перекрыла всплывающая подсказка или уходящее меню: закрыть
  // лист — это его служебный шаг, а не проверяемое поведение.
  Navigator.of(tester.element(sheet)).pop();
  await waitGone(tester, sheet, what: 'закрытый лист выбора');
}

/// Назначает капитана и вице-капитана — без них состав не сохраняется.
///
/// `SquadDraft.problem` требует обе повязки (`squad_draft.dart:149`), и кнопка
/// сохранения до этого просто погашена. Прогон, собравший пятнадцать и
/// упёршийся в серую кнопку, выглядел бы отказом бэкенда — хотя приложение
/// ровно так и задумано: повязки ставит человек.
Future<void> appointArmbands(WidgetTester tester, AppL10n l10n) async {
  final starters = find.byWidgetPredicate(
    (widget) =>
        widget is SquadSlot &&
        widget.player != null &&
        widget.benchOrder == null,
  );
  for (final label in [l10n.fantasyMakeCaptain, l10n.fantasyMakeViceCaptain]) {
    // Каждый раз берётся первый БЕЗ повязки: вице-капитаном не может стать тот,
    // кто уже капитан, и приложение такую кнопку гасит.
    final free = find.byWidgetPredicate(
      (widget) =>
          widget is SquadSlot &&
          widget.player != null &&
          widget.benchOrder == null &&
          !widget.isCaptain &&
          !widget.isViceCaptain,
    );
    expect(free, findsWidgets, reason: 'в старте некому дать повязку');
    await tester.tap(free.first);
    await waitFor(tester, find.text(label), what: 'панель выбранного игрока');
    await tester.tap(find.text(label));
    await tester.pump(_tick);
    await tester.pump(_tick);
  }
  expect(
    starters,
    findsWidgets,
    reason: 'после повязок старт опустел — состав собран неверно',
  );
}

/// Сколько мест в составе занято.
int filledSlots(WidgetTester tester) => tester
    .widgetList<SquadSlot>(find.byType(SquadSlot))
    .where((slot) => slot.player != null)
    .length;
