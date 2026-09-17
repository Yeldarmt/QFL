import 'dart:io';

import 'package:integration_test/integration_test_driver_extended.dart';

/// Драйвер рантайм-прогона: складывает снимки экрана в `build/screenshots/`.
///
/// Расширенный драйвер, а не обычный `integrationDriver`, ровно ради снимков:
/// на устройстве кадр умеет отдать только он (`takeScreenshot` в приложении
/// без него не работает вовсе). Всё остальное — сам сценарий — живёт в
/// `integration_test/`, и драйвер о нём ничего не знает.
Future<void> main() async {
  await integrationDriver(
    onScreenshot: (name, bytes, [args]) async {
      final file = File('build/screenshots/$name.png');
      await file.parent.create(recursive: true);
      await file.writeAsBytes(bytes);
      return true;
    },
  );
}
