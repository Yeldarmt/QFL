import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:yaml/yaml.dart';

void main() {
  test('версия приложения не разошлась с pubspec.yaml', () {
    // `AppConfig.appVersion` уезжает в `/devices/` и понадобится сверке
    // `min_app_version` (§6.1, этап 9). Значение — константа сборки, а не
    // чтение пакета (§11: без зависимости, где хватает своего), и разъехаться
    // с `pubspec.yaml` оно может только молча — этот тест и есть страховка.
    final pubspec = loadYaml(File('pubspec.yaml').readAsStringSync()) as Map;
    final version = (pubspec['version'] as String).split('+').first;

    expect(AppConfig.appVersion, version);
  });
}
