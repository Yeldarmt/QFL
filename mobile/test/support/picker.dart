import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

/// Прокручивает открытый лист выбора игрока до строки [row].
///
/// Понадобилось на неделе 8: строка прайс-листа несёт очки, форму, владение и
/// пометку пропуска и стала вдвое выше, так что весь список разом не
/// монтируется даже на высоком тестовом холсте — `ListView.builder` строит
/// только видимое. До этого тесты тапали по любой строке напрямую, и обрыв
/// вышел бы не «строка ниже экрана», а «виджета нет вовсе».
///
/// Уже видимую строку не трогает: лишняя прокрутка сдвигала бы лист там, где
/// проверяется вовсе не она.
///
/// Общий на все тесты выбора, а не по копии в файле: копии разошлись бы
/// выбором прокручиваемого — в листе их два, горизонтальные фильтры и сам
/// список, — и вторая копия однажды взяла бы фильтры.
Future<void> scrollPickerTo(WidgetTester tester, Finder row) async {
  if (row.evaluate().isNotEmpty) return;
  await tester.scrollUntilVisible(
    row,
    200,
    scrollable: find
        .descendant(
          of: find.byType(DraggableScrollableSheet),
          matching: find.byType(Scrollable),
        )
        .last,
  );
  await tester.pumpAndSettle();
}
