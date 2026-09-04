import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/push/device_environment.dart';
import 'package:qfl/core/push/device_registry.dart';
import 'package:qfl/core/push/firebase_push_messaging.dart';
import 'package:qfl/core/push/push_analytics.dart';
import 'package:qfl/core/push/push_controller.dart';
import 'package:qfl/core/push/push_messaging.dart';

/// Канал пушей. В тестах подменяется заглушкой: живого FCM там нет.
final pushMessagingProvider = Provider<PushMessaging>(
  (ref) => FirebasePushMessaging(),
);

/// Платформенные поля устройства.
final deviceEnvironmentProvider = Provider<DeviceEnvironment>(
  (ref) => const PlatformDeviceEnvironment(),
);

/// Устройство на бэкенде.
final deviceRegistryProvider = Provider<DeviceRegistry>(
  (ref) => DeviceRegistry(api: ref.watch(apiProvider)),
);

/// Аналитика пушей (§9). Наполняется на этапе 9 (R11).
final pushAnalyticsProvider = Provider<PushAnalytics>(
  (ref) => const SilentPushAnalytics(),
);

/// Жизненный цикл пушей.
final pushControllerProvider = NotifierProvider<PushController, PushStatus>(
  PushController.new,
);
