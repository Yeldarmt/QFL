import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/club_monogram.dart';

/// Оборачивает монограмму в тему приложения.
Widget wrap(Widget child) => MaterialApp(
      theme: AppTheme.dark,
      home: Scaffold(body: Center(child: child)),
    );

/// Цвет подложки монограммы.
Color backgroundOf(WidgetTester tester) {
  final container = tester.widget<Container>(
    find.descendant(
      of: find.byType(ClubMonogram),
      matching: find.byType(Container),
    ),
  );
  return (container.decoration! as BoxDecoration).color!;
}

/// Цвет буквы.
Color letterColorOf(WidgetTester tester) {
  final text = tester.widget<Text>(
    find.descendant(
      of: find.byType(ClubMonogram),
      matching: find.byType(Text),
    ),
  );
  return text.style!.color!;
}

void main() {
  group('ClubMonogram', () {
    testWidgets('берёт первую букву названия', (tester) async {
      await tester.pumpWidget(wrap(const ClubMonogram(name: 'Қайрат')));

      expect(find.text('Қ'), findsOneWidget);
    });

    testWidgets('рисует на фирменном цвете клуба', (tester) async {
      await tester.pumpWidget(
        wrap(const ClubMonogram(name: 'Астана', colorHex: '#FFDD00')),
      );

      expect(backgroundOf(tester), const Color(0xFFFFDD00));
    });

    testWidgets('без цвета клуба падает на цвет темы', (tester) async {
      // `primary_color` пуст у всех шестнадцати клубов в season_2026.json,
      // то есть ровно в тех данных, на которых идёт разработка. Без фолбэка
      // монограмма была бы невидимой.
      await tester.pumpWidget(
        wrap(const ClubMonogram(name: 'Астана', colorHex: '')),
      );

      expect(
        backgroundOf(tester),
        AppTheme.dark.colorScheme.surfaceContainerHighest,
      );
    });

    testWidgets('мусор вместо цвета не роняет экран', (tester) async {
      // Цвет приходит из внешнего источника через парсер, доверять его
      // формату нельзя.
      for (final broken in ['#12345', 'кайрат', '#GGGGGG', '#']) {
        await tester.pumpWidget(
          wrap(ClubMonogram(name: 'Тобыл', colorHex: broken)),
        );

        expect(
          backgroundOf(tester),
          AppTheme.dark.colorScheme.surfaceContainerHighest,
          reason: 'цвет «$broken» должен был отброситься',
        );
      }
    });

    testWidgets('буква контрастна к светлому и к тёмному клубному цвету',
        (tester) async {
      await tester.pumpWidget(
        wrap(const ClubMonogram(name: 'Астана', colorHex: '#FFDD00')),
      );
      expect(letterColorOf(tester), Colors.black);

      await tester.pumpWidget(
        wrap(const ClubMonogram(name: 'Ордабасы', colorHex: '#101820')),
      );
      expect(letterColorOf(tester), Colors.white);
    });

    testWidgets('пустое название не роняет экран', (tester) async {
      await tester.pumpWidget(wrap(const ClubMonogram(name: '   ')));

      expect(find.byType(ClubMonogram), findsOneWidget);
    });
  });

  group('parseHexColor', () {
    test('разбирает цвет с решёткой и без', () {
      expect(parseHexColor('#1B7F5A'), const Color(0xFF1B7F5A));
      expect(parseHexColor('1B7F5A'), const Color(0xFF1B7F5A));
    });

    test('непрозрачность добавляется, а не берётся из строки', () {
      // Бэкенд отдаёт `#RRGGBB` (max_length=7), альфы в строке нет — цвет без
      // явной непрозрачности вышел бы полностью прозрачным.
      expect(parseHexColor('#000000')!.a, 1.0);
    });

    test('на мусоре возвращает null, а не чёрный', () {
      expect(parseHexColor(null), isNull);
      expect(parseHexColor(''), isNull);
      expect(parseHexColor('#12345'), isNull);
      expect(parseHexColor('#ZZZZZZ'), isNull);
    });
  });
}
