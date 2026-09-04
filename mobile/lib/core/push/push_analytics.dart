import 'package:qfl/core/push/push_notification.dart';

/// Шов аналитики пушей (§9).
///
/// Два события из четырнадцати — `push_received` и `push_opened` — существуют
/// только внутри пуш-слоя (R11), то есть увидеть их больше неоткуда. Сам
/// отправитель событий появится на этапе 9 вместе с Firebase Analytics, а шов
/// заведён сейчас: иначе этап 9 переписывал бы обработчики пуша, только что
/// принятые заказчиком (решение 8 kickoff этапа 6).
abstract interface class PushAnalytics {
  /// Пуш доехал до приложения.
  void received(PushNotification push);

  /// По пушу нажали.
  void opened(PushNotification push);
}

/// Заглушка до этапа 9: события никуда не уходят.
class SilentPushAnalytics implements PushAnalytics {
  /// Создаёт заглушку.
  const SilentPushAnalytics();

  @override
  void received(PushNotification push) {}

  @override
  void opened(PushNotification push) {}
}
