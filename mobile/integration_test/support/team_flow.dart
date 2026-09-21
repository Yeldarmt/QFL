// Шаги рантайм-прогона недели 9: команда на поле, смена эмблемы, шеринг.
//
// Отдельным файлом от `picker_flow.dart`: тот держит путь до шита выбора
// игрока и обратно, общий для всех недель, а здесь — то, что появилось
// неделей 9 и дальше по сценарию идёт ПОСЛЕ собранного состава.
//
// Про шеринг. Системный лист — единственное место сценария, куда прогон не
// заходит: `SharePlus` открывает активность операционной системы, драйвер ею
// не управляет, и `share` не вернётся, пока лист не закроют руками — то есть
// прогон встал бы намертво. Подменяется ТОЛЬКО он: карточка рисуется
// настоящим `CardRenderer` настоящими кадрами и настоящими шрифтами, фото
// игроков загружаются по сети, а PNG пишет на диск сам `share_plus` — прогон
// читает этот файл и проверяет, что он не пуст.

import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/emblem_palette.dart';
import 'package:qfl/core/widgets/team_emblem.dart';
import 'package:qfl/l10n/app_l10n.dart';

import 'picker_flow.dart';

/// Канал системного листа шеринга.
///
/// Имя продублировано из `share_plus_platform_interface`
/// (`method_channel_share.dart:19`), а не импортировано оттуда: пакет —
/// транзитивная зависимость, и прямой импорт означал бы вписать его в
/// `pubspec.yaml` ради одной константы (CLAUDE.md).
const _shareChannel = MethodChannel('dev.fluttercommunity.plus/share');

/// Ответ платформы «человек поделился»: тем же значением отвечает настоящий
/// канал, и по нему `ShareService` решает, слать ли событие аналитики.
const _shareSuccess = 'dev.fluttercommunity.plus/share/success';

/// Что ушло в системный лист.
class SharedCard {
  /// Создаёт запись об одном открытии листа.
  const SharedCard({
    required this.path,
    required this.mimeType,
    required this.text,
  });

  /// Путь к PNG, который `share_plus` записал на устройстве.
  final String path;

  /// Тип вложения, как его увидит принимающее приложение.
  final String mimeType;

  /// Подпись к картинке.
  final String text;

  /// Размер записанного файла в байтах.
  int get bytes => File(path).lengthSync();
}

/// Сколько ждать карточку: её рисуют настоящие кадры и ждёт загрузка фото.
const _shareWait = Duration(seconds: 30);

/// Выполняет [action] и ждёт карточку, перехватив системный лист шеринга.
///
/// Возвращает то, что ушло бы в лист; `null` — лист так и не открылся.
/// Ожидание внутри, а не в сценарии: открытие листа видно только отсюда —
/// экран после снимка выглядит ровно так же, как до него.
Future<SharedCard?> captureShare(
  WidgetTester tester,
  Future<void> Function() action, {
  Duration timeout = _shareWait,
}) async {
  SharedCard? shared;
  final messenger = tester.binding.defaultBinaryMessenger
    ..setMockMethodCallHandler(_shareChannel, (call) async {
      if (call.method != 'share') return null;
      final arguments = (call.arguments as Map).cast<String, Object?>();
      final paths = (arguments['paths'] as List?)?.cast<String>() ?? const [];
      final types =
          (arguments['mimeTypes'] as List?)?.cast<String>() ?? const [];
      if (paths.isNotEmpty) {
        shared = SharedCard(
          path: paths.first,
          mimeType: types.isEmpty ? '' : types.first,
          text: (arguments['text'] as String?) ?? '',
        );
      }
      return _shareSuccess;
    });

  try {
    await action();
    final deadline = DateTime.now().add(timeout);
    while (shared == null && DateTime.now().isBefore(deadline)) {
      await tester.pump(tick);
    }
  } finally {
    messenger.setMockMethodCallHandler(_shareChannel, null);
  }
  return shared;
}

/// Эмблема, которая стоит у команды сейчас, — из шапки экрана.
TeamEmblem currentEmblem(WidgetTester tester) =>
    tester.widget<TeamEmblem>(find.byType(TeamEmblem).first);

/// Меняет эмблему команды через лист выбора и возвращает выбранное.
///
/// Символ и цвет берутся ОТЛИЧНЫМИ от нынешних: кнопка сохранения погашена,
/// пока ничего не изменилось (`team_emblem_sheet.dart`), и прогон, ткнувший в
/// то же самое, упёрся бы в серую кнопку, а выглядело бы это отказом сервера.
Future<TeamEmblem> changeEmblem(WidgetTester tester, AppL10n l10n) async {
  final before = currentEmblem(tester);
  final symbol = EmblemSymbolEnum.$valuesDefined.firstWhere(
    (option) => option != before.symbol,
  );
  final color = EmblemColorEnum.$valuesDefined.firstWhere(
    (option) => option != before.color,
  );

  await tester.tap(find.byTooltip(l10n.fantasyEmblemChange));
  await waitFor(
    tester,
    find.text(l10n.fantasyEmblemTitle),
    what: 'лист выбора эмблемы',
  );

  // Варианты выбираются по тому, что на них нарисовано, а НЕ по подписи для
  // скринридера: `find.bySemanticsLabel` отдаёт узел семантики, его центр
  // приходится на пустое место листа, и прогон трижды тыкал мимо — кнопка
  // сохранения оставалась погашенной, а выглядело это как молчание бэкенда.
  //
  // Символ ищется ДО выбора: пока он не выбран, его глиф в листе один — на
  // своей плитке. После выбора тот же глиф появляется на всех восьми кружках
  // цвета, поэтому цвет ищется уже заливкой, а не иконкой.
  final symbolTile = find.descendant(
    of: find.byType(BottomSheet),
    matching: find.byIcon(iconOfEmblemSymbol(symbol)),
  );
  expect(
    symbolTile,
    findsOneWidget,
    reason: 'в листе нет плитки символа «${symbol.label(l10n)}»',
  );
  await tester.tap(symbolTile);
  await tester.pump(tick);

  final colorTile = find.byWidgetPredicate((widget) {
    if (widget is! Container) return false;
    final decoration = widget.decoration;
    return decoration is BoxDecoration &&
        decoration.shape == BoxShape.circle &&
        decoration.color == emblemColorOf(color);
  });
  expect(
    colorTile,
    findsOneWidget,
    reason: 'в листе нет кружка цвета «${color.label(l10n)}»',
  );
  await tester.tap(colorTile);
  await tester.pump(tick);

  await tester.tap(find.text(l10n.fantasySave));
  await waitFor(
    tester,
    find.text(l10n.fantasyEmblemSaved),
    what: 'подтверждение «эмблема сохранена» от бэкенда',
  );
  await waitGone(
    tester,
    find.text(l10n.fantasyEmblemTitle),
    what: 'закрытый лист выбора эмблемы',
  );

  return TeamEmblem(symbol: symbol, color: color);
}
