import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Название языка для списка выбора.
///
/// Каждый язык подписан на себе самом и не переводится: носитель ищет свой
/// язык глазами, и «Казахский» в английском интерфейсе он не узнает.
/// Строки всё равно живут в ARB — иначе `flutter analyze` и `i18n-sweep`
/// увидели бы здесь хардкод, а правило «ни одной строки вне ARB» перестало
/// бы быть проверяемым.
extension AppLanguageLabel on AppLanguage {
  /// Собственное название языка.
  String label(AppL10n l10n) => switch (this) {
        AppLanguage.kk => l10n.languageNameKk,
        AppLanguage.ru => l10n.languageNameRu,
        AppLanguage.en => l10n.languageNameEn,
      };
}
