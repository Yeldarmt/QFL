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

  /// Выбирает название из тройки `name_kk / name_ru / name_en`.
  ///
  /// **Нужен не везде, а там, где перевыбрать язык у сервера нельзя.** Обычно
  /// названия приходят уже на языке запроса (`Accept-Language`), и клиент из
  /// трёх полей не выбирает: провайдер данных зависит от [AppLanguage] и
  /// перезапрашивает ответ при смене языка (`matches_providers.dart`,
  /// `catalog_providers.dart`, `config_provider.dart`). Исключение — профиль:
  /// он намеренно не кешируется (в нём личные данные) и обязан выглядеть
  /// законченным без сети, поэтому смена языка в офлайне не может стоить ему
  /// перезапроса. Ровно на этот случай контракт и везёт три поля (§3.4).
  ///
  /// Откат на русский повторяет серверный `localized_name`: пустым бывает
  /// казахское или английское поле у сущностей, которым источник перевода не
  /// даёт, а русское заполнено всегда.
  static String pickName({
    required String nameKk,
    required String nameRu,
    required String nameEn,
    required AppLanguage language,
  }) =>
      switch (language) {
        AppLanguage.kk => nameKk,
        AppLanguage.ru => nameRu,
        AppLanguage.en => nameEn,
      }
          .ifEmpty(nameRu);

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

extension on String {
  /// Себя, а пустую строку — [fallback].
  String ifEmpty(String fallback) => isEmpty ? fallback : this;
}
