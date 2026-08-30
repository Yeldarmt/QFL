import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/l10n/app_language.dart';

import '../support/app_harness.dart';

void main() {
  group('язык интерфейса', () {
    testWidgets('первый запуск на русской системе даёт казахский интерфейс',
        (tester) async {
      // §3.1: казахский независимо от языка системы. Системная локаль здесь
      // русская — именно тот случай, в котором приложение могло бы «угадать»
      // язык и нарушить требование.
      tester.platformDispatcher.localeTestValue = const Locale('ru');
      addTearDown(tester.platformDispatcher.clearLocaleTestValue);

      await pumpApp(tester);

      // Название встречается дважды: в шапке экрана и в нижней навигации.
      expect(find.text('Матчтар'), findsWidgets);
      expect(find.text('Матчи'), findsNothing);
    });

    testWidgets('первый запуск предлагает сменить язык', (tester) async {
      await pumpApp(tester, languagePromptSeen: false);

      // Предложение показывается поверх уже отрисованного интерфейса, а не
      // вместо него: приложение стартом не гейтится.
      expect(find.text('Тілді таңдаңыз'), findsOneWidget);
      expect(find.text('Матчтар'), findsWidgets);
    });

    testWidgets('предложение продублировано на языке системы', (tester) async {
      // Иначе человек с русским телефоном видит при первом запуске только
      // казахский текст, которого не читает, — а §3.1 требует предложения
      // «явного», не просто присутствующего.
      tester.platformDispatcher.localeTestValue = const Locale('ru');
      addTearDown(tester.platformDispatcher.clearLocaleTestValue);

      await pumpApp(tester, languagePromptSeen: false);

      expect(find.text('Тілді таңдаңыз'), findsOneWidget);
      expect(
        find.text(
          'Приложение открывается на казахском. При желании переключите язык.',
        ),
        findsOneWidget,
      );
    });

    testWidgets('дубля нет, когда язык системы уже выбран', (tester) async {
      // Выбор русского прямо в листе делает основную строку русской — вторая
      // такая же была бы копией.
      tester.platformDispatcher.localeTestValue = const Locale('ru');
      addTearDown(tester.platformDispatcher.clearLocaleTestValue);
      await pumpApp(tester, languagePromptSeen: false);

      await tester.tap(find.text('Русский').last);
      await tester.pumpAndSettle();

      expect(
        find.text(
          'Приложение открывается на казахском. При желании переключите язык.',
        ),
        findsOneWidget,
      );
    });

    testWidgets('на казахской системе второй строки нет', (tester) async {
      tester.platformDispatcher.localeTestValue = const Locale('kk');
      addTearDown(tester.platformDispatcher.clearLocaleTestValue);

      await pumpApp(tester, languagePromptSeen: false);

      expect(find.text('Тілді таңдаңыз'), findsOneWidget);
      expect(
        find.text(
          'Қолданба қазақ тілінде ашылады. Қаласаңыз, басқа тілге ауысыңыз.',
        ),
        findsOneWidget,
      );
    });

    testWidgets('второй запуск предложение не повторяет', (tester) async {
      await pumpApp(tester);

      expect(find.text('Тілді таңдаңыз'), findsNothing);
    });

    testWidgets('переключение меняет интерфейс без перезапуска',
        (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      expect(find.text('Тіл'), findsOneWidget);

      await tester.tap(find.text('Русский'));
      await tester.pumpAndSettle();

      // Меняется весь интерфейс, включая нижнюю навигацию, а не только экран,
      // на котором стоял переключатель.
      expect(find.text('Язык'), findsOneWidget);
      expect(find.text('Матчи'), findsWidgets);
      expect(find.text('Матчтар'), findsNothing);
    });

    testWidgets('выбор переживает перезапуск', (tester) async {
      final store = await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('English'));
      await tester.pumpAndSettle();

      expect(store.language, AppLanguage.en);

      await restartApp(tester, store);

      expect(find.text('Matches'), findsWidgets);
    });

    testWidgets('системные строки Flutter тоже казахские', (tester) async {
      // Без делегатов `flutter_localizations` подписи самого Material —
      // кнопка «назад», подтверждения диалогов — остались бы английскими
      // посреди казахского интерфейса.
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Қаріп сынағы'));
      await tester.pumpAndSettle();

      final context = tester.element(find.byType(BackButton));
      expect(MaterialLocalizations.of(context).backButtonTooltip, 'Артқа');
    });

    testWidgets('сохранённый язык применяется до первого кадра',
        (tester) async {
      // Приложение не должно мигнуть казахским, прежде чем применить выбор:
      // настройки читаются в main до runApp.
      await pumpApp(tester, language: 'ru');
      await tester.pump();

      expect(find.text('Матчи'), findsWidgets);
      expect(find.text('Матчтар'), findsNothing);
    });
  });
}
