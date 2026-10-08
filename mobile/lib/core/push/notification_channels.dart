import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// Имена каналов уведомлений Android на языке приложения.
@immutable
class NotificationChannelNames {
  /// Создаёт набор имён.
  const NotificationChannelNames({required this.match, required this.fantasy});

  /// Имя канала матчевых пушей (голы, составы, старт и финал).
  final String match;

  /// Имя канала пушей фэнтези (дедлайн, очки тура).
  final String fantasy;

  @override
  bool operator ==(Object other) =>
      other is NotificationChannelNames &&
      other.match == match &&
      other.fantasy == fantasy;

  @override
  int get hashCode => Object.hash(match, fantasy);
}

/// Каналы уведомлений Android (этап 3a QFL-closed-test).
///
/// Без своего канала FCM кладёт пуш в `fcm_fallback_notification_channel`
/// («Miscellaneous», важность DEFAULT), и гол не всплывает баннером.
/// Идентификаторы совпадают с теми, что бэкенд кладёт в
/// `android.notification.channel_id`
/// (`backend/apps/devices/push_categories.py`).
///
/// Каналы создаёт нативный код через [MethodChannel], а не пакет
/// `flutter_local_notifications` (решение 4 kickoff этапа 6): ради одного
/// вызова `createNotificationChannel` второй путь навигации рядом с
/// диплинками не нужен.
// Интерфейс с одним методом — шов подмены в тестах, как у соседних портов.
// ignore: one_member_abstracts
abstract interface class NotificationChannels {
  /// Создаёт каналы или обновляет их имена.
  ///
  /// Повторный вызов с тем же id обновляет имя; важность после создания
  /// меняет только пользователь.
  Future<void> sync(NotificationChannelNames names);
}

/// Реализация через платформенный канал; вне Android — без действия.
class PlatformNotificationChannels implements NotificationChannels {
  /// Создаёт реализацию.
  const PlatformNotificationChannels();

  /// Имя платформенного канала; то же — в `MainActivity.kt`.
  static const channelName = 'kz.qfl.qfl/notification_channels';

  static const _channel = MethodChannel(channelName);

  @override
  Future<void> sync(NotificationChannelNames names) async {
    if (kIsWeb || defaultTargetPlatform != TargetPlatform.android) return;
    try {
      await _channel.invokeMethod<void>('sync', {
        'match': names.match,
        'fantasy': names.fantasy,
      });
    } on PlatformException {
      // Не авария: без своего канала пуш придёт в системный по умолчанию.
    } on MissingPluginException {
      // Сборка без нативной части (тесты).
    }
  }
}
