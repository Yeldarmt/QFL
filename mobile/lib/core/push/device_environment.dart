import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:flutter_timezone/flutter_timezone.dart';
import 'package:qfl/api/export.dart';

/// То, что об устройстве знает только платформа.
///
/// Отдельной абстракцией, потому что оба поля отвечают платформенным каналом
/// (`MethodChannel`), которого в тестах нет: без границы проверить сборку тела
/// регистрации было бы нечем.
abstract interface class DeviceEnvironment {
  /// Платформа в терминах контракта; `null` — ни iOS, ни Android.
  PlatformEnum? get platform;

  /// IANA-имя таймзоны устройства или `null`, если платформа его не отдала.
  Future<String?> timezone();
}

/// Платформенная реализация [DeviceEnvironment].
class PlatformDeviceEnvironment implements DeviceEnvironment {
  /// Создаёт источник платформенных полей.
  const PlatformDeviceEnvironment();

  @override
  PlatformEnum? get platform {
    // В браузере `defaultTargetPlatform` называет систему ПОД браузером, то
    // есть Chrome на Android представился бы android-устройством и занял чужой
    // push-токен. Контракт знает ровно две платформы (§2.4), web среди них нет.
    if (kIsWeb) return null;

    return switch (defaultTargetPlatform) {
      TargetPlatform.iOS => PlatformEnum.ios,
      TargetPlatform.android => PlatformEnum.android,
      _ => null,
    };
  }

  @override
  Future<String?> timezone() async {
    try {
      final info = await FlutterTimezone.getLocalTimezone();
      return info.identifier;
    } on PlatformException {
      // Тихие часы тогда считаются по дефолту бэкенда (`Asia/Almaty`), а не
      // перестают работать вовсе: поле необязательное, и неприсланное
      // значение оставляет сохранённое (`devices/services.py:80`).
      return null;
    } on MissingPluginException {
      return null;
      // Молчащий канал — это ровно то, чем пакет отвечает в тестовом
      // окружении и на платформе без реализации, а поднимает он при этом
      // `ArgumentError`, а не `PlatformException` (`flutter_timezone.dart:22`).
      // Без этой ветки регистрация устройства падала бы целиком из-за
      // необязательного поля — найдено виджет-тестом на реализации этапа 6.
      // ignore: avoid_catching_errors
    } on ArgumentError {
      return null;
    }
  }
}
