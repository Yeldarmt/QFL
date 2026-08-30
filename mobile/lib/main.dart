import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/app.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();

  // Настройки читаются до первого кадра: язык интерфейса известен сразу, и
  // приложение не мигает казахским, прежде чем применить выбор пользователя.
  // Это локальное чтение — в отличие от `/config/`, стартом оно не рискует.
  final prefs = await SharedPreferences.getInstance();

  runApp(
    ProviderScope(
      overrides: [
        settingsStoreProvider.overrideWithValue(SettingsStore(prefs)),
      ],
      child: const QflApp(),
    ),
  );
}
