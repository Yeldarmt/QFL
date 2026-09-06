/// Сравнение версии сборки с минимальной поддерживаемой (§7).
///
/// Версию сборки берём из `AppConfig.appVersion` — она заведена на этапе 6 и
/// уже сверяется с `pubspec.yaml` тестом `test/core/config/app_version_test.dart`.
library;

/// Старее ли [current] чем [minimum] — то есть требуется ли обновление (§7).
///
/// Неразобранная версия — это «обновление не требуется», и так нарочно:
/// подать сюда мусор может только бэкенд (`QFL_MIN_APP_VERSION` — свободная
/// строка в настройках деплоя), и опечатка в ней не имеет права запереть
/// приложение у всех разом. Ошибка в сторону «пустим» здесь дешевле ошибки в
/// сторону «заблокируем».
bool isUpdateRequired({required String current, required String minimum}) {
  final currentParts = _parse(current);
  final minimumParts = _parse(minimum);
  if (currentParts == null || minimumParts == null) return false;

  // Длина сравнивается по большей из двух: «1.0» против «1.0.1» — это разные
  // версии, и недостающая часть значит ноль, а не «совпало».
  final length = currentParts.length > minimumParts.length
      ? currentParts.length
      : minimumParts.length;
  for (var i = 0; i < length; i++) {
    final mine = i < currentParts.length ? currentParts[i] : 0;
    final required = i < minimumParts.length ? minimumParts[i] : 0;
    if (mine != required) return mine < required;
  }
  return false;
}

/// Числа версии; `null` — строка версией не является.
List<int>? _parse(String version) {
  // Номер сборки после `+` и предрелизный суффикс после `-` отбрасываются:
  // `1.0.0+42` и `1.0.0` — одна и та же версия для force-update.
  final core = version.split('+').first.split('-').first.trim();
  if (core.isEmpty) return null;

  final parts = <int>[];
  for (final part in core.split('.')) {
    final number = int.tryParse(part);
    if (number == null || number < 0) return null;
    parts.add(number);
  }
  return parts;
}
