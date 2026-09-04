import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:qfl/core/push/push_messaging.dart';
import 'package:qfl/core/push/push_notification.dart';

/// Канал пушей поверх Firebase Cloud Messaging (§6.4).
class FirebasePushMessaging implements PushMessaging {
  /// Создаёт канал. Firebase поднимается в [configure], а не здесь: до него
  /// ещё надо узнать, есть ли в сборке конфигурация проекта.
  FirebasePushMessaging();

  FirebaseMessaging? _messaging;

  @override
  Future<bool> configure() async {
    // В браузере Firebase не поднимаем вовсе, и это не осторожность, а
    // единственный корректный путь. Пушей в web у приложения нет: FCM там
    // требует VAPID-ключа и своего service worker'а, которых проект не
    // заводил, а `DeviceEnvironment.platform` на web отдаёт `null` — то есть
    // устройство и зарегистрировать нечем (контракт знает ios и android).
    // При этом `Firebase.initializeApp()` без опций на web не «отвечает
    // отказом»: он падает на `assert(options != null)`
    // (`firebase_core_web/src/firebase_core_web.dart:357`), а `AssertionError`
    // — это `Error`, а не `Exception`, и мимо `catch` ниже он уходит наружу
    // необработанным. Найдено devtools-verify этапа 6: красная ошибка в
    // консоли на каждом старте web-сборки. Плюс отказ здесь экономит
    // инъекцию JS SDK Firebase в `head` страницы (`_initializeCore`).
    if (kIsWeb) return false;

    try {
      await Firebase.initializeApp();
    } on Exception {
      // Конфигурации проекта в сборке нет: `google-services.json` и
      // `GoogleService-Info.plist` держит владелец проекта, а не репозиторий
      // (§11, R8). Приложение продолжает работать без пушей — падение здесь
      // означало бы, что CI и любая сборка со стороны не запускаются вовсе.
      return false;
    }

    final messaging = FirebaseMessaging.instance;
    // iOS по умолчанию прячет нотификацию, пока приложение открыто. Баннер
    // включается здесь, а SnackBar (решение 4 kickoff этапа 6) остаётся ради
    // Android, где системного баннера в открытом приложении нет вовсе.
    await messaging.setForegroundNotificationPresentationOptions(
      alert: true,
      badge: true,
      sound: true,
    );
    _messaging = messaging;
    return true;
  }

  @override
  Future<bool> requestPermission() async {
    final messaging = _messaging;
    if (messaging == null) return false;

    final settings = await messaging.requestPermission();
    // `provisional` — тихое разрешение iOS: нотификации приходят сразу в
    // «Историю», без диалога. Для нас это разрешение: пуш доставляется.
    return settings.authorizationStatus == AuthorizationStatus.authorized ||
        settings.authorizationStatus == AuthorizationStatus.provisional;
  }

  @override
  Future<String?> token() async {
    final messaging = _messaging;
    if (messaging == null) return null;

    try {
      return await messaging.getToken();
    } on FirebaseException {
      // На iOS токен FCM выдаётся только после того, как APNs выдал свой, и
      // до этого попытка отвечает отказом. Регистрация тогда не происходит, а
      // повторится на следующем старте — и на подписке `tokenRefreshes`,
      // которая доедет сама, как только APNs ответит.
      return null;
    }
  }

  @override
  Stream<String> tokenRefreshes() =>
      _messaging?.onTokenRefresh ?? const Stream.empty();

  @override
  Stream<PushNotification> arrivals() => FirebaseMessaging.onMessage.map(_read);

  @override
  Stream<PushNotification> openings() =>
      FirebaseMessaging.onMessageOpenedApp.map(_read);

  @override
  Future<PushNotification?> launchOpening() async {
    final message = await _messaging?.getInitialMessage();
    return message == null ? null : _read(message);
  }

  PushNotification _read(RemoteMessage message) => PushNotification.fromMessage(
    data: message.data,
    title: message.notification?.title,
    body: message.notification?.body,
  );
}
