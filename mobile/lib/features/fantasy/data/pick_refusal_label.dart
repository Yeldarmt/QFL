import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подпись отказа выбора игрока.
///
/// Отдельно от подписей серверных кодов (`error_labels.dart`), потому что
/// отказ считает клиент и до всякого запроса. Но слова у денег и у лимита
/// клуба — те же самые: скажи экран «дорого», а сервер — «не хватает
/// бюджета», человек прочёл бы это как две разные причины.
extension PickRefusalLabel on PickRefusal {
  /// Текст отказа на языке интерфейса.
  String label(AppL10n l10n) => switch (this) {
    PickRefusal.alreadyPicked => l10n.fantasyPickRefusalAlreadyPicked,
    PickRefusal.positionFull => l10n.fantasyPickRefusalPositionFull,
    PickRefusal.budget => l10n.errorBudgetExceeded,
    PickRefusal.clubLimit => l10n.errorClubLimit,
  };
}
