import 'dart:convert';

import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/settings/push_preferences.dart';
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
  static const _pushKey = 'settings.push';
  static const _registrationReportedKey = 'settings.registration_reported';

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

  /// Уходило ли уже событие «регистрация завершена» (§9).
  ///
  /// Флаг нужен потому, что контракт входа регистрацию от повторного входа не
  /// отличает: `POST /auth/phone/verify/` отвечает парой токенов и молчит о
  /// том, завёл ли он аккаунт (`apps/accounts/services.sign_in_by_phone`
  /// отбрасывает признак `created`). Считать регистрацией первый успешный вход
  /// на этом устройстве — не обходной путь, а ровно та мерка, которой считает
  /// воронку §9: она строится по установкам, и переустановка для Firebase тоже
  /// новая установка.
  bool get registrationReported =>
      _prefs.getBool(_registrationReportedKey) ?? false;

  /// Отмечает, что событие регистрации отправлено.
  Future<void> markRegistrationReported() =>
      _prefs.setBool(_registrationReportedKey, true);

  /// Последнее известное состояние настроек пушей.
  ///
  /// Одной строкой JSON, а не полем на тумблер: набор категорий меняется
  /// вместе с контрактом, и семь ключей хранилища на шесть тумблеров плюс
  /// тихие часы разъехались бы при первой же новой категории.
  PushPreferences get pushPreferences {
    final raw = _prefs.getString(_pushKey);
    if (raw == null) return const PushPreferences();
    try {
      final decoded = jsonDecode(raw);
      if (decoded is! Map<String, Object?>) return const PushPreferences();
      return PushPreferences.fromJson(decoded);
    } on FormatException {
      // Битая строка от прошлой версии — не повод падать на старте: настройки
      // перечитаются из ответа бэкенда при первой же регистрации.
      return const PushPreferences();
    }
  }

  /// Запоминает настройки пушей.
  Future<void> setPushPreferences(PushPreferences preferences) =>
      _prefs.setString(_pushKey, jsonEncode(preferences.toJson()));
}
