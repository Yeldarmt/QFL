import 'dart:async';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/push/device_environment.dart';
import 'package:qfl/core/push/push_analytics.dart';
import 'package:qfl/core/push/push_messaging.dart';
import 'package:qfl/core/push/push_notification.dart';

/// Канал пушей без Firebase: живого FCM в тестах нет.
class FakePushMessaging implements PushMessaging {
  /// Создаёт канал, который отвечает так, как задано.
  FakePushMessaging({
    this.configured = true,
    this.permitted = true,
    this.deviceToken = 'fcm-token-1',
    this.launch,
  }) {
    addTearDown(() async {
      await _arrivals.close();
      await _openings.close();
      await _refreshes.close();
    });
  }

  /// Есть ли в сборке конфигурация Firebase (R8).
  bool configured;

  /// Дал ли человек разрешение на уведомления.
  bool permitted;

  /// Токен, который отдаёт канал; `null` — не отдал.
  String? deviceToken;

  /// Тап, которым приложение подняли из закрытого состояния.
  PushNotification? launch;

  final StreamController<PushNotification> _arrivals =
      StreamController<PushNotification>.broadcast();
  final StreamController<PushNotification> _openings =
      StreamController<PushNotification>.broadcast();
  final StreamController<String> _refreshes =
      StreamController<String>.broadcast();

  /// Пуш пришёл в открытое приложение.
  void arrive(PushNotification push) => _arrivals.add(push);

  /// По нотификации нажали, пока приложение было в фоне.
  void tap(PushNotification push) => _openings.add(push);

  /// FCM выдал новый токен.
  void refreshToken(String token) {
    deviceToken = token;
    _refreshes.add(token);
  }

  @override
  Future<bool> configure() async => configured;

  @override
  Future<bool> requestPermission() async => permitted;

  @override
  Future<String?> token() async => deviceToken;

  @override
  Stream<String> tokenRefreshes() => _refreshes.stream;

  @override
  Stream<PushNotification> arrivals() => _arrivals.stream;

  @override
  Stream<PushNotification> openings() => _openings.stream;

  @override
  Future<PushNotification?> launchOpening() async => launch;
}

/// Платформенные поля устройства без платформенного канала.
class FakeDeviceEnvironment implements DeviceEnvironment {
  /// Создаёт источник с заданными значениями.
  FakeDeviceEnvironment({
    this.platform = PlatformEnum.android,
    this.zone = 'Asia/Almaty',
  });

  @override
  PlatformEnum? platform;

  /// IANA-имя таймзоны; `null` — платформа его не отдала.
  String? zone;

  @override
  Future<String?> timezone() async => zone;
}

/// Аналитика, которая только запоминает события (§9, R11).
class RecordingPushAnalytics implements PushAnalytics {
  /// Создаёт аналитику-запись.
  RecordingPushAnalytics();

  /// Пуши, о доставке которых сообщили.
  final List<PushNotification> receivedPushes = [];

  /// Пуши, по которым нажали.
  final List<PushNotification> openedPushes = [];

  @override
  void received(PushNotification push) => receivedPushes.add(push);

  @override
  void opened(PushNotification push) => openedPushes.add(push);
}
