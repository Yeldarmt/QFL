import 'package:qfl/core/push/push_notification.dart';

/// Канал пушей — то, чем приложение говорит с FCM.
///
/// Абстракцией, а не прямыми вызовами `FirebaseMessaging` из контроллера, по
/// той же причине, по которой на бэкенде есть `DataProvider`: канал требует
/// живого Firebase, которого нет ни в тестах, ни в web-сборке, а правила
/// («когда спрашивать разрешение», «что делать с тапом») проверять надо. За
/// этой границей специфика Firebase и заканчивается — выше по слоям ездит
/// [PushNotification], а не `RemoteMessage`.
abstract interface class PushMessaging {
  /// Поднимает канал. `false` — Firebase в этой сборке не сконфигурирован.
  ///
  /// Не авария: секреты проекта в репозиторий не кладутся (§11, R8), поэтому
  /// сборка без `google-services.json` обязана работать — просто без пушей.
  Future<bool> configure();

  /// Спрашивает разрешение на уведомления. `false` — отказ.
  Future<bool> requestPermission();

  /// Токен этого устройства или `null`, если канал его не дал.
  Future<String?> token();

  /// Новые токены: FCM меняет их сам, без участия приложения.
  Stream<String> tokenRefreshes();

  /// Пуши, пришедшие в открытое приложение.
  Stream<PushNotification> arrivals();

  /// Тапы по нотификации, когда приложение было в фоне.
  Stream<PushNotification> openings();

  /// Тап, которым приложение подняли из закрытого состояния, или `null`.
  Future<PushNotification?> launchOpening();
}
