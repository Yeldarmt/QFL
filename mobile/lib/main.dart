import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/app.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/monitoring/app_sentry.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<void> main() async {
  // Sentry оборачивает ВЕСЬ старт, а не только `runApp`: чтения ниже — это
  // платформенные каналы, и падают они по-настоящему (повреждённое защищённое
  // хранилище на Android — известный случай). Оставь их снаружи — и ровно тот
  // краш, из-за которого приложение не открывается, оказался бы единственным,
  // которого мониторинг не видит. Без DSN обёртка ничего не делает и просто
  // выполняет тело (§7, `runWithSentry`).
  await runWithSentry(() async {
    // Внутри зоны, но первым: `SharedPreferences` и защищённое хранилище — это
    // платформенные каналы, и без binding они недоступны. Sentry поднимает его
    // и сам, но только когда DSN задан, — здесь вызов нужен и для сборки без
    // мониторинга.
    WidgetsFlutterBinding.ensureInitialized();

    // Настройки читаются до первого кадра: язык интерфейса известен сразу, и
    // приложение не мигает казахским, прежде чем применить выбор пользователя.
    // Это локальное чтение — в отличие от `/config/`, стартом оно не рискует.
    final prefs = await SharedPreferences.getInstance();

    // Токены — тоже до первого кадра, и по той же причине: экран обязан сразу
    // знать, есть аккаунт или нет. Читается защищённое хранилище платформы, а
    // не сеть: вход не проверяется, проверяется только его наличие.
    final tokens = await TokenStore.open();

    runApp(
      ProviderScope(
        overrides: [
          settingsStoreProvider.overrideWithValue(SettingsStore(prefs)),
          tokenStoreProvider.overrideWithValue(tokens),
        ],
        child: const QflApp(),
      ),
    );
  });
}
