import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/push/push_host.dart';
import 'package:qfl/core/router/app_router.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/startup/startup_gate.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/update/update_gate.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Корень приложения.
class QflApp extends ConsumerStatefulWidget {
  /// Создаёт корневой виджет.
  const QflApp({super.key});

  @override
  ConsumerState<QflApp> createState() => _QflAppState();
}

class _QflAppState extends ConsumerState<QflApp> {
  @override
  void initState() {
    super.initState();
    // `app_open` — первая ступень воронки §9, и отсчитывается она от запуска
    // приложения, а не от возвращения из фона: возвращения Firebase считает
    // сам (`session_start`), а вот «сколько установок вообще открылось» —
    // именно то, с чем сравнивается число регистраций.
    ref.read(analyticsProvider).send(
          AnalyticsEvent.appOpen(isAuthenticated: ref.read(sessionProvider)),
        );
  }

  @override
  Widget build(BuildContext context) {
    final language = ref.watch(languageProvider);

    return MaterialApp.router(
      onGenerateTitle: (context) => AppL10n.of(context).appTitle,
      routerConfig: ref.watch(routerProvider),
      // Пуш-слой оборачивает всё дерево: разрешение спрашивается после первого
      // кадра, а уведомление в открытом приложении показывается поверх любого
      // экрана и потому требует `ScaffoldMessenger` из `MaterialApp`. Гейт
      // обновления стоит снаружи него — почему именно так, в `UpdateGate`.
      // Экран загрузки — между ними: снимается, как только известен конфиг,
      // и запрос разрешения на пуши не всплывает поверх заставки.
      builder: (context, child) => UpdateGate(
        child: StartupGate(
          child: PushHost(child: child ?? const SizedBox.shrink()),
        ),
      ),
      theme: AppTheme.dark,
      // Тёмная тема — не «как в системе», а единственная (§8). Светлая
      // появится вместе с макетами, и `themeMode` тогда станет настройкой.
      themeMode: ThemeMode.dark,
      // Локаль задаётся приложением, а не системой: на устройстве с русской
      // системой интерфейс остаётся казахским, пока пользователь не выберет
      // другой язык (§3.1).
      locale: Locale(language.code),
      localizationsDelegates: AppL10n.localizationsDelegates,
      supportedLocales: AppL10n.supportedLocales,
    );
  }
}
