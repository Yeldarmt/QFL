import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/push/push_host.dart';
import 'package:qfl/core/router/app_router.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Корень приложения.
class QflApp extends ConsumerWidget {
  /// Создаёт корневой виджет.
  const QflApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final language = ref.watch(languageProvider);

    return MaterialApp.router(
      onGenerateTitle: (context) => AppL10n.of(context).appTitle,
      routerConfig: ref.watch(routerProvider),
      // Пуш-слой оборачивает всё дерево: разрешение спрашивается после первого
      // кадра, а уведомление в открытом приложении показывается поверх любого
      // экрана и потому требует `ScaffoldMessenger` из `MaterialApp`.
      builder: (context, child) =>
          PushHost(child: child ?? const SizedBox.shrink()),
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
