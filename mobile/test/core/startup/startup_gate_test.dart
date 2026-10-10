import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/startup/launch_screen.dart';
import 'package:qfl/core/startup/startup_gate.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/update/update_gate.dart';
import 'package:qfl/l10n/app_l10n.dart';

import '../../support/fixtures.dart' as fixtures;

/// Экран загрузки ждёт `/config/`, но не дольше двух секунд (AC-6c.2–6c.3
/// QFL-closed-test).
///
/// Конфиг подменяется контроллером, которым тест управляет сам: так видно
/// обе границы — ответ раньше потолка и его отсутствие до потолка, — без
/// таймингов настоящей сети.
const _app = Text('приложение');

/// Конфиг, который отдаётся только по команде теста.
class _ManualConfig extends ConfigController {
  static Completer<Cached<Config>> pending = Completer();

  @override
  Future<Cached<Config>> build() => pending.future;
}

Cached<Config> _config({String minAppVersion = '1.0.0'}) => Cached(
      value: Config.fromJson(fixtures.config(minAppVersion: minAppVersion)),
      fetchedAt: DateTime(2026, 10, 10),
      isStale: false,
    );

Future<ProviderContainer> _pump(WidgetTester tester) async {
  _ManualConfig.pending = Completer();
  await tester.pumpWidget(
    ProviderScope(
      overrides: [configProvider.overrideWith(_ManualConfig.new)],
      child: MaterialApp(
        theme: AppTheme.dark,
        localizationsDelegates: AppL10n.localizationsDelegates,
        supportedLocales: AppL10n.supportedLocales,
        locale: const Locale('kk'),
        // Гейты — в том же порядке, что в `app.dart`: обновление снаружи.
        home: const UpdateGate(child: StartupGate(child: _app)),
      ),
    ),
  );
  return ProviderScope.containerOf(tester.element(find.byType(StartupGate)));
}

void main() {
  testWidgets('пока конфига нет — экран загрузки с надписью', (tester) async {
    await _pump(tester);

    expect(find.byType(LaunchScreen), findsOneWidget);
    expect(find.text('QFL'), findsOneWidget);
    expect(find.text('ФЭНТЕЗИ-ФУТБОЛ'), findsOneWidget);
    expect(find.text('приложение'), findsNothing);
  });

  testWidgets('конфиг пришёл раньше потолка — приложение сразу', (
    tester,
  ) async {
    await _pump(tester);
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('приложение'), findsNothing);

    _ManualConfig.pending.complete(_config());
    await tester.pump();

    // Сразу, а не по таймеру: экран загрузки не держит лишнего.
    expect(find.text('приложение'), findsOneWidget);
    expect(find.byType(LaunchScreen), findsNothing);
  });

  testWidgets('конфига нет и за две секунды — приложение без него', (
    tester,
  ) async {
    // AC-6c.3: первый запуск без сети и без кеша не превращается в вечную
    // заставку.
    await _pump(tester);

    await tester.pump(StartupGate.patience - const Duration(milliseconds: 1));
    expect(find.byType(LaunchScreen), findsOneWidget);

    await tester.pump(const Duration(milliseconds: 1));
    expect(find.text('приложение'), findsOneWidget);
  });

  testWidgets('ошибка конфига снимает гейт, не дожидаясь потолка', (
    tester,
  ) async {
    await _pump(tester);

    _ManualConfig.pending.completeError(StateError('нет сети'));
    await tester.pump();

    expect(find.text('приложение'), findsOneWidget);
  });

  testWidgets('перезагрузка конфига после старта заставку не возвращает', (
    tester,
  ) async {
    // Конфиг перезапрашивается при смене языка: заставка посреди работы
    // читалась бы как перезапуск приложения.
    final container = await _pump(tester);
    _ManualConfig.pending.complete(_config());
    await tester.pump();

    _ManualConfig.pending = Completer();
    container.invalidate(configProvider);
    await tester.pump();

    expect(container.read(configProvider).isLoading, isTrue);
    expect(find.text('приложение'), findsOneWidget);
    expect(find.byType(LaunchScreen), findsNothing);
  });

  testWidgets('устаревшая версия — сразу экран обновления, приложение не '
      'мелькает', (tester) async {
    // AC-6c.3: ради этого гейт и ждёт конфиг — без него устаревшее
    // приложение успевало показать интерфейс до экрана обновления.
    await _pump(tester);
    expect(find.text('приложение'), findsNothing);

    _ManualConfig.pending.complete(_config(minAppVersion: '9.0.0'));
    await tester.pump();

    expect(find.text('Қосымшаны жаңарту қажет'), findsOneWidget);
    expect(find.byType(LaunchScreen), findsNothing);
    expect(find.text('приложение'), findsNothing);
  });
}
