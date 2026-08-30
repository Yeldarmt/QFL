import 'package:flutter/widgets.dart';

/// Языки, которые поддерживает приложение (ТЗ §2.3).
///
/// Казахский — по умолчанию: он первый в списке и на него же приходится
/// откат, когда язык системы приложению незнаком.
enum AppLanguage {
  /// Қазақша — язык по умолчанию.
  kk('kk'),

  /// Русский.
  ru('ru'),

  /// English.
  en('en');

  const AppLanguage(this.code);

  /// Код для заголовка `Accept-Language` и для полей `name_kk / name_ru / name_en`.
  final String code;

  /// Язык по умолчанию — казахский (§2.3).
  static const AppLanguage fallback = AppLanguage.kk;

  /// Язык системы, если приложение его знает, иначе [fallback].
  ///
  /// Языком приложения НЕ является: §2.3 требует казахский даже на устройстве
  /// с русской системой. Нужен предложению при первом запуске — чтобы показать
  /// пояснение ещё и на языке, который пользователь точно читает.
  ///
  /// Локаль берётся у биндинга, а не у `PlatformDispatcher.instance`: тестовое
  /// окружение подменяет её именно там, и с синглтоном метод был бы
  /// непроверяемым — на живом устройстве это один и тот же источник.
  static AppLanguage ofSystem() => fromCode(
        WidgetsBinding.instance.platformDispatcher.locale.languageCode,
      );

  /// Разбирает код языка; всё незнакомое сводится к [fallback].
  ///
  /// Регистр и региональный суффикс игнорируются: `KK`, `kk-KZ` и `kk` —
  /// один и тот же язык.
  static AppLanguage fromCode(String code) {
    final primary = code.split(RegExp('[-_]')).first.toLowerCase();
    for (final language in AppLanguage.values) {
      if (language.code == primary) return language;
    }
    return fallback;
  }
}
