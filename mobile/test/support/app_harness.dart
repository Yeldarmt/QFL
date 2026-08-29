import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/app.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Поднимает приложение целиком — с роутером, темой и локализацией.
///
/// Настройки задаются значениями, а не мокой: тесты проверяют поведение
/// первого запуска и переживание перезапуска, а это и есть содержимое
/// хранилища.
Future<SettingsStore> pumpApp(
  WidgetTester tester, {
  String? language,
  bool languagePromptSeen = true,
}) async {
  final store = await _store(
    language: language,
    languagePromptSeen: languagePromptSeen,
  );
  await tester.pumpWidget(
    ProviderScope(
      overrides: [settingsStoreProvider.overrideWithValue(store)],
      child: const QflApp(),
    ),
  );
  await tester.pumpAndSettle();
  return store;
}

/// Перезапускает приложение на том же хранилище.
///
/// Так проверяется, что выбор языка пережил закрытие приложения: состояние
/// Riverpod создаётся заново, а настройки остаются те же.
Future<void> restartApp(WidgetTester tester, SettingsStore store) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [settingsStoreProvider.overrideWithValue(store)],
      child: const QflApp(),
    ),
  );
  await tester.pumpAndSettle();
}

Future<SettingsStore> _store({
  required String? language,
  required bool languagePromptSeen,
}) async {
  SharedPreferences.setMockInitialValues({
    'settings.language': ?language,
    'settings.language_prompt_seen': languagePromptSeen,
  });
  return SettingsStore(await SharedPreferences.getInstance());
}
