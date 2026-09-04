import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:qfl/core/share/card_renderer.dart';
import 'package:qfl/core/share/share_channel.dart';

/// Рендерер, который не рисует, а запоминает, что просили нарисовать.
///
/// Настоящий снимок в виджет-тесте невозможен: `RepaintBoundary.toImage` ждёт
/// двух кадров живого движка, а `pumpAndSettle` их не даёт. Что именно попало
/// на холст, проверяется на самих карточках (`share_cards_test.dart`); здесь
/// проверяется путь от кнопки до системного листа.
class FakeCardRenderer implements CardRenderer {
  /// Карточка последнего снимка; `null` — рисовать не просили.
  Widget? card;

  /// Ссылки, которые рендерер получил на предзагрузку.
  List<String> images = const [];

  /// Размер холста последнего снимка.
  Size? size;

  /// Нарисовать не удалось — вернуть `null` вместо картинки.
  bool fails = false;

  @override
  Future<Uint8List?> render({
    required BuildContext context,
    required Widget card,
    required Size size,
    Iterable<String> images = const [],
    double pixelRatio = 3,
  }) async {
    this.card = card;
    this.size = size;
    this.images = images.toList();
    return fails ? null : Uint8List.fromList(const [137, 80, 78, 71]);
  }
}

/// Системный лист, записывающий то, чем поделились.
class FakeShareChannel implements ShareChannel {
  /// Тексты, ушедшие в лист без картинки.
  final texts = <String>[];

  /// Подписи к картинкам.
  final captions = <String>[];

  /// Имена файлов картинок.
  final fileNames = <String>[];

  /// Лист не открывается — платформа отвечает отказом.
  bool fails = false;

  @override
  Future<void> shareText(String text) async {
    if (fails) throw StateError('лист недоступен');
    texts.add(text);
  }

  @override
  Future<void> shareImage({
    required Uint8List image,
    required String fileName,
    required String text,
  }) async {
    if (fails) throw StateError('лист недоступен');
    captions.add(text);
    fileNames.add(fileName);
  }
}
