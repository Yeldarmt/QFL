import 'package:flutter/material.dart';
import 'package:qfl/core/share/card_renderer.dart';
import 'package:qfl/core/share/share_channel.dart';

/// Сборка «нарисовать карточку и отдать её системному листу».
///
/// Сервисом, а не кодом в виджете (CLAUDE.md): порядок здесь не украшение —
/// сначала холст, потом лист, и лист не открывается, если рисовать было нечем.
class ShareService {
  /// Создаёт сервис.
  const ShareService({required this.renderer, required this.channel});

  /// Рендерер карточки.
  final CardRenderer renderer;

  /// Канал системного листа.
  final ShareChannel channel;

  /// Рисует [card] и открывает лист с картинкой; `false` — не получилось.
  ///
  /// Отказ возвращается значением, а не исключением: единственное, что с ним
  /// делает экран, — показывает строку «не удалось», и отличать «не нарисовали»
  /// от «лист не открылся» человеку нечем.
  Future<bool> shareCard({
    required BuildContext context,
    required Widget card,
    required Size size,
    required String fileName,
    required String text,
    Iterable<String> images = const [],
  }) async {
    final image = await renderer.render(
      context: context,
      card: card,
      size: size,
      images: images,
    );
    if (image == null) return false;

    return _guard(
      () => channel.shareImage(image: image, fileName: fileName, text: text),
    );
  }

  /// Открывает лист с текстом; `false` — не получилось.
  Future<bool> shareText(String text) => _guard(() => channel.shareText(text));

  /// Выполняет [action], гася отказ платформы.
  ///
  /// `on Object`, а не `on Exception`: платформенный канал отвечает и
  /// `Error`'ами — на неделе 7 это уже стоило старта приложения на web, где
  /// `AssertionError` уходил мимо `on Exception` (журнал этапа 6). Лист
  /// шеринга поддерживают не все платформы, и его отказ не должен ронять
  /// экран, с которого им поделились.
  Future<bool> _guard(Future<void> Function() action) async {
    try {
      await action();
      return true;
    } on Object {
      return false;
    }
  }
}
