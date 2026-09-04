import 'dart:typed_data';

import 'package:share_plus/share_plus.dart';

/// Системный лист шеринга — единственный выход наружу из приложения (§10).
///
/// Интерфейсом, а не прямым вызовом `SharePlus`: лист живёт в платформенном
/// канале, которого в виджет-тесте нет вовсе, и без подмены любой тест про
/// шеринг проверял бы `MissingPluginException`, а не то, чем поделились.
abstract interface class ShareChannel {
  /// Открывает лист с текстом.
  Future<void> shareText(String text);

  /// Открывает лист с картинкой [image] и подписью [text].
  ///
  /// [fileName] видит принимающее приложение — Telegram подписывает им
  /// вложение.
  Future<void> shareImage({
    required Uint8List image,
    required String fileName,
    required String text,
  });
}

/// Лист операционной системы.
class SystemShareChannel implements ShareChannel {
  /// Создаёт канал.
  const SystemShareChannel();

  @override
  Future<void> shareText(String text) => SharePlus.instance.share(
    ShareParams(text: text, mailToFallbackEnabled: false),
  );

  @override
  Future<void> shareImage({
    required Uint8List image,
    required String fileName,
    required String text,
  }) => SharePlus.instance.share(
    ShareParams(
      text: text,
      // Байтами, а не своим файлом во временной папке: `XFile.fromData`
      // избавляет от `dart:io`, который на web не компилируется вовсе, — а
      // временный файл `share_plus` пишет внутри себя тем же
      // `Directory.systemTemp` и без `path_provider` (решение 1 kickoff).
      files: [XFile.fromData(image, mimeType: 'image/png', name: fileName)],
      // Имя из `XFile.fromData` теряется везде, кроме web: `cross_file` его не
      // переносит, и без переопределения вложение уезжает безымянным.
      fileNameOverrides: [fileName],
      // Почта — не канал шеринга этого продукта (§3.2 называет Telegram и
      // WhatsApp), а `share_plus` по умолчанию подставляет `mailto:`, когда
      // `navigator.share` недоступен. Найдено рантайм-проверкой на web:
      // нажатие молча открывало почтовый клиент вместо листа, и отказ,
      // который экран умеет объяснить строкой, до него не доходил.
      // Скачивание файла (`downloadFallbackEnabled`) при этом оставлено: оно
      // отдаёт человеку ровно ту картинку, которой он хотел поделиться.
      mailToFallbackEnabled: false,
    ),
  );
}
