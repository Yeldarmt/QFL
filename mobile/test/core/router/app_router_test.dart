import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/router/app_router.dart';
import 'package:qfl/core/router/app_routes.dart';

import '../../support/app_harness.dart';

/// Текущий адрес роутера.
String currentLocation(WidgetTester tester) {
  final context = tester.element(find.byType(NavigationBar));
  return GoRouter.of(context).state.uri.toString();
}

void main() {
  group('навигация', () {
    testWidgets('стартует на матчах, а не в заглушке фэнтези', (tester) async {
      await pumpApp(tester);

      // Фэнтези — первый таб (§8), но до недели 6 там заглушка, и открывать
      // приложение в неё значит показывать «раздел в разработке» вместо
      // содержимого.
      expect(currentLocation(tester), AppRoutes.matches);
    });

    testWidgets('каждый таб даёт адресуемый роут', (tester) async {
      await pumpApp(tester);

      const expected = {
        'Фэнтези': AppRoutes.fantasy,
        'Кесте': AppRoutes.standings,
        'Лигалар': AppRoutes.leagues,
        'Профиль': AppRoutes.profile,
        'Матчтар': AppRoutes.matches,
      };

      for (final entry in expected.entries) {
        await tester.tap(find.text(entry.key).last);
        await tester.pumpAndSettle();
        expect(
          currentLocation(tester),
          entry.value,
          reason: 'таб ${entry.key} не встал на свой адрес',
        );
      }
    });

    testWidgets('возврат с вложенного экрана оставляет на своём табе',
        (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      await tester.tap(find.text('Қаріп сынағы'));
      await tester.pumpAndSettle();
      expect(currentLocation(tester), AppRoutes.glyphProbe);

      // Кнопка «назад» ищется по типу, а не через `tester.pageBack()`: тот
      // ищет её по английскому тултипу, а интерфейс здесь казахский.
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();

      expect(currentLocation(tester), AppRoutes.profile);
      expect(find.text('Тіл'), findsOneWidget);
    });

    testWidgets('таб помнит вложенный экран при возврате на него',
        (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Қаріп сынағы'));
      await tester.pumpAndSettle();

      // Уход на соседний таб и обратно не должен ронять стек профиля:
      // у каждого таба своя история.
      await tester.tap(find.text('Кесте').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      expect(currentLocation(tester), AppRoutes.glyphProbe);
    });

    testWidgets('повторный тап по табу возвращает его в корень',
        (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Қаріп сынағы'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      expect(currentLocation(tester), AppRoutes.profile);
    });

    test('адрес вложенного экрана собирается из родительского', () {
      // Путь пишется относительным ('glyphs'), а адрес — константой:
      // если они разойдутся, диплинк с недели 7 приведёт в никуда.
      expect(AppRoutes.glyphProbe, '${AppRoutes.profile}/glyphs');
    });

    testWidgets('роутер переживает смену языка', (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      await tester.tap(find.text('English'));
      await tester.pumpAndSettle();

      // Роутер не пересоздаётся при смене языка — иначе открытый экран
      // сбрасывался бы на стартовый таб.
      expect(currentLocation(tester), AppRoutes.profile);
      expect(find.text('Language'), findsOneWidget);
    });
  });

  test('routerProvider отдаёт один и тот же роутер', () {
    final container = ProviderContainer();
    addTearDown(container.dispose);

    expect(
      identical(
        container.read(routerProvider),
        container.read(routerProvider),
      ),
      isTrue,
    );
  });
}
