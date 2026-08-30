import 'package:qfl/core/l10n/app_language.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Настройки, которые переживают перезапуск приложения.
///
/// Тонкая обёртка над [SharedPreferences]: ключи хранилища не должны
/// разъезжаться по экранам, а типы — угадываться в местах чтения.
class SettingsStore {
  /// Создаёт хранилище поверх уже открытых [SharedPreferences].
  const SettingsStore(this._prefs);

  final SharedPreferences _prefs;

  static const _languageKey = 'settings.language';
  static const _languagePromptSeenKey = 'settings.language_prompt_seen';

  /// Язык, выбранный пользователем, или `null`, если выбора ещё не было.
  ///
  /// Отличать `null` от казахского обязательно: язык по умолчанию тоже
  /// казахский (§3.1), и без этого различия предложение сменить язык
  /// показывалось бы при каждом запуске.
  AppLanguage? get language {
    final code = _prefs.getString(_languageKey);
    // Незнакомый код — не выбор, а мусор от прошлой версии приложения:
    // `fromCode` свёл бы его к казахскому и выдал за осознанный выбор.
    if (code == null) return null;
    return AppLanguage.values.where((l) => l.code == code).firstOrNull;
  }

  /// Запоминает выбор языка.
  Future<void> setLanguage(AppLanguage language) =>
      _prefs.setString(_languageKey, language.code);

  /// Показывали ли уже предложение сменить язык (§3.1).
  bool get languagePromptSeen =>
      _prefs.getBool(_languagePromptSeenKey) ?? false;

  /// Отмечает, что предложение показано, — второй раз оно не появится.
  Future<void> markLanguagePromptSeen() =>
      _prefs.setBool(_languagePromptSeenKey, true);
}
