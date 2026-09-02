import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Показывает состояние неудачной загрузки на языке [locale].
Future<AppL10n> pumpFailure(
  WidgetTester tester,
  Object error, {
  String locale = 'kk',
  VoidCallback? onRetry,
}) async {
  await tester.pumpWidget(
    MaterialApp(
      theme: AppTheme.dark,
      locale: Locale(locale),
      localizationsDelegates: AppL10n.localizationsDelegates,
      supportedLocales: AppL10n.supportedLocales,
      home: Scaffold(
        body: LoadFailureView(error: error, onRetry: onRetry ?? () {}),
      ),
    ),
  );
  await tester.pumpAndSettle();
  return AppL10n.delegate.load(Locale(locale));
}

void main() {
  testWidgets('отказ по правилу показан своей подписью', (tester) async {
    // До этого этапа перерасход бюджета и лимит по клубам приходили на экран
    // одинаковым «не удалось загрузить», и пользователь не знал, что чинить.
    final l10n = await pumpFailure(
      tester,
      const ApiDomainError(code: 'club_limit', statusCode: 400),
    );

    expect(find.text(l10n.errorClubLimit), findsOneWidget);
    expect(find.text(l10n.loadErrorTitle), findsNothing);
  });

  testWidgets('у отказа по правилу нет кнопки повтора', (tester) async {
    // Повторять нечего: ответ сервера не изменится от второго запроса.
    final l10n = await pumpFailure(
      tester,
      const ApiDomainError(code: 'round_locked', statusCode: 400),
    );

    expect(find.text(l10n.errorRoundLocked), findsOneWidget);
    expect(find.text(l10n.retry), findsNothing);
  });

  testWidgets('незнакомый код оставляет кнопку повтора', (tester) async {
    // Глобальный обработчик бэкенда заворачивает в конверт `{code}` ЛЮБОЙ
    // отказ, включая обычный 404 справочной части. Живой путь: битая ссылка на
    // клуб (`qfl://teams/abc`) даёт `/teams/0` → 404 `{"code":"not_found"}`.
    // По одному наличию конверта экран отнимал кнопку — и показывал при этом
    // «Попробуйте ещё раз». Найдено pro-review всей ветки.
    final l10n = await pumpFailure(
      tester,
      const ApiDomainError(code: 'not_found', statusCode: 404),
    );

    expect(find.text(l10n.retry), findsOneWidget);
    expect(find.text(l10n.loadErrorTitle), findsOneWidget);
  });

  testWidgets('запасной код сервера тоже оставляет повтор', (tester) async {
    // `error`/`domain_error` означают дефект на стороне сервера, а не действие
    // пользователя, — то есть вторая попытка как раз может пройти.
    final l10n = await pumpFailure(
      tester,
      const ApiDomainError(code: 'domain_error', statusCode: 400),
    );

    expect(find.text(l10n.retry), findsOneWidget);
  });

  testWidgets('текст сервера пользователю не показывается', (tester) async {
    // `detail` русский, интерфейс казахский (§3.1) — поле для логов.
    await pumpFailure(
      tester,
      const ApiDomainError(
        code: 'budget_exceeded',
        statusCode: 400,
        detail: 'Состав стоит 104.5 при бюджете серии 100.0.',
      ),
    );

    expect(find.textContaining('104.5'), findsNothing);
  });

  testWidgets('подпись отказа берётся на языке интерфейса', (tester) async {
    for (final locale in ['kk', 'ru', 'en']) {
      final l10n = await pumpFailure(
        tester,
        const ApiDomainError(code: 'chip_spent', statusCode: 400),
        locale: locale,
      );

      expect(find.text(l10n.errorChipSpent), findsOneWidget, reason: locale);
    }
  });

  testWidgets('офлайн по-прежнему офлайн, а не отказ по правилу',
      (tester) async {
    final l10n = await pumpFailure(tester, const ApiUnavailable());

    expect(find.text(l10n.offlineTitle), findsOneWidget);
    expect(find.text(l10n.retry), findsOneWidget);
  });

  testWidgets('ошибка без кода остаётся общей ошибкой загрузки',
      (tester) async {
    final l10n = await pumpFailure(
      tester,
      const ApiBadStatus(statusCode: 503),
    );

    expect(find.text(l10n.loadErrorTitle), findsOneWidget);
    expect(find.text(l10n.retry), findsOneWidget);
  });

  testWidgets('незнакомый код показывает причину и выход, а не пустоту',
      (tester) async {
    // Такое приходит при двух живых версиях приложения, когда сервер уже
    // завёл новый отказ. Раньше здесь показывалась подпись `errorGeneric`
    // БЕЗ кнопки повтора — то есть текст «попробуйте ещё раз» и никакой
    // возможности попробовать. Теперь незнакомый код считается обычной
    // неудачей загрузки: она объяснена и её можно повторить.
    final l10n = await pumpFailure(
      tester,
      const ApiDomainError(code: 'sudden_new_refusal', statusCode: 400),
    );

    expect(find.text(l10n.loadErrorTitle), findsOneWidget);
    expect(find.text(l10n.retry), findsOneWidget);
  });

  testWidgets('кнопка повтора работает там, где она есть', (tester) async {
    var retried = 0;
    final l10n = await pumpFailure(
      tester,
      const ApiTimeout(),
      onRetry: () => retried++,
    );

    await tester.tap(find.text(l10n.retry));
    expect(retried, 1);
  });
}
