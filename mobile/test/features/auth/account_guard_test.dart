import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/router/app_routes.dart';

import '../../support/app_harness.dart';

/// Текущий адрес роутера.
///
/// Контекст берётся у первого `Scaffold`, а не у нижней навигации: экран
/// входа открывается поверх оболочки, и `NavigationBar` на нём отсутствует.
String _location(WidgetTester tester) {
  final context = tester.element(find.byType(Scaffold).first);
  return GoRouter.of(context).state.uri.toString();
}

/// Открывает таб по его подписи в нижней навигации.
Future<void> _openTab(WidgetTester tester, String label) async {
  await tester.tap(find.text(label).last);
  await tester.pumpAndSettle();
}

void main() {
  const saved = TokenPair(access: 'a1', refresh: 'r1');

  group('без аккаунта', () {
    testWidgets('таб фэнтези просит войти, а не показывает раздел', (
      tester,
    ) async {
      await pumpApp(tester);
      await _openTab(tester, 'Фэнтези');

      expect(find.text('Аккаунт қажет'), findsOneWidget);
      // Заголовок таба на месте: пользователь видит, где он, а не пустой
      // экран входа поверх всего приложения.
      expect(_location(tester), AppRoutes.fantasy);
      expect(find.byType(NavigationBar), findsOneWidget);
    });

    testWidgets('лиги закрыты так же, как фэнтези', (tester) async {
      await pumpApp(tester);
      await _openTab(tester, 'Лигалар');

      expect(find.text('Аккаунт қажет'), findsOneWidget);
    });

    testWidgets('справочная часть открывается как раньше', (tester) async {
      // §4.5: аккаунт спрашивается только на входе в фэнтези. Матчи, таблица
      // и профиль обязаны работать без него.
      await pumpApp(tester);

      for (final tab in ['Матчтар', 'Кесте', 'Профиль']) {
        await _openTab(tester, tab);
        expect(
          find.text('Аккаунт қажет'),
          findsNothing,
          reason: 'таб $tab потребовал аккаунт',
        );
      }
    });

    testWidgets('из закрытого таба уходят одним касанием', (tester) async {
      // Ради этого требование аккаунта и живёт внутри таба: на этапе 8
      // стартовым экраном станет фэнтези, и полноэкранный вход встречал бы
      // каждый первый запуск, отрезая справочную часть.
      await pumpApp(tester);
      await _openTab(tester, 'Фэнтези');

      await _openTab(tester, 'Матчтар');

      expect(_location(tester), AppRoutes.matches);
    });

    testWidgets('кнопка ведёт на вход, возврат приводит обратно в фэнтези', (
      tester,
    ) async {
      await pumpApp(tester);
      await _openTab(tester, 'Фэнтези');

      await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
      await tester.pumpAndSettle();
      expect(_location(tester), AppRoutes.signIn);

      // Кнопка «назад» ищется по типу: `pageBack` знает её по английскому
      // тултипу, а интерфейс здесь казахский.
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();

      expect(_location(tester), AppRoutes.fantasy);
    });
  });

  group('с сохранённым входом', () {
    testWidgets('таб фэнтези открывается без требования аккаунта', (
      tester,
    ) async {
      await pumpApp(tester, tokens: saved);
      await _openTab(tester, 'Фэнтези');

      expect(find.text('Аккаунт қажет'), findsNothing);
      // Внутри — сам раздел, а не требование входа. Сети у теста нет, поэтому
      // «Моя команда» показывает отказ загрузки: важно, что это её состояние,
      // а не guard'а — до него запрос вообще не дошёл бы.
      expect(find.text('Байланыс жоқ'), findsOneWidget);
    });

    testWidgets('перезапуск приложения входа не требует', (tester) async {
      // Повторный вход стоит SMS (§6.3), поэтому пара обязана переживать
      // закрытие приложения.
      final store = await pumpApp(tester, tokens: saved);

      await restartApp(tester, store);
      await _openTab(tester, 'Фэнтези');

      expect(find.text('Аккаунт қажет'), findsNothing);
    });
  });
}
