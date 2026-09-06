import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/update/app_version.dart';

/// Нужно ли запереть приложение до обновления (§7).
///
/// Конфига ещё нет — не заперто: `configProvider` устроен cache-first и старт
/// приложения не гейтит нарочно (`config_provider.dart:14-17`), то есть
/// «ответа пока нет» — это штатное состояние первых миллисекунд, а не авария.
/// Блокировать по неизвестной версии значило бы запирать человека на ровном
/// месте при слабой сети (§3.4). Значение из кеша при этом считается
/// известным: конфиг кешируется наравне со справочными экранами, и вчерашняя
/// минимальная версия — куда лучшая опора, чем её отсутствие (решение 4
/// kickoff этапа 9).
final updateRequiredProvider = Provider<bool>((ref) {
  final config = ref.watch(configProvider).value?.value;
  if (config == null) return false;

  return isUpdateRequired(
    current: AppConfig.appVersion,
    minimum: config.minAppVersion,
  );
});

/// Адрес приложения в сторе своей платформы; пусто — адреса нет.
///
/// Пусто — это не сбой, а сегодняшнее состояние: приложение не опубликовано
/// (§10), и бэкенд отдаёт пустые строки. Экран блокировки по пустоте прячет
/// кнопку, а не уводит человека на несуществующую страницу стора (решение 1
/// kickoff этапа 9).
///
/// Платформа берётся из `defaultTargetPlatform`, а не из `dart:io`: последний
/// не компилируется на web, куда приложение выходит рантайм-проверкой.
final storeUrlProvider = Provider<String>((ref) {
  final config = ref.watch(configProvider).value?.value;
  if (config == null) return '';

  return switch (defaultTargetPlatform) {
    TargetPlatform.iOS || TargetPlatform.macOS => config.storeUrlIos,
    _ => config.storeUrlAndroid,
  };
});
