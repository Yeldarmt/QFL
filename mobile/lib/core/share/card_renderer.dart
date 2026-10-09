import 'dart:typed_data';
import 'dart:ui' as ui;

import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/theme/app_theme.dart';

/// Рисует виджет в PNG, не показывая его человеку.
///
/// Без пакета: `RepaintBoundary.toImage` умеет это сам, и `screenshot` дал бы
/// зависимость ради тридцати строк (§11, решение 1 kickoff этапа 8).
///
/// Карточка вставляется в `Overlay` живого дерева и сдвигается за край экрана,
/// а не рисуется в стороне: логотипы клубов приходят `Image.network`, и вне
/// дерева им неоткуда взять ни провайдеры, ни кеш картинок — на холсте
/// оказалась бы пустота вместо клубов. `Offstage` и нулевая прозрачность по
/// той же причине не годятся: и то и другое отменяет отрисовку, то есть
/// красить было бы нечего.
class CardRenderer {
  /// Создаёт рендерер.
  const CardRenderer();

  /// PNG карточки [card] размером [size]; `null` — нарисовать не удалось.
  ///
  /// [images] — ссылки, которые обязаны доехать ДО снимка: сеть не ждёт кадра,
  /// и незагруженный логотип попал бы в картинку пустым местом.
  ///
  /// [pixelRatio] 3 при холсте 360×450 даёт 1080×1350 — размер, который
  /// мессенджеры показывают без своего пересжатия.
  Future<Uint8List?> render({
    required BuildContext context,
    required Widget card,
    required Size size,
    Iterable<String> images = const [],
    double pixelRatio = 3,
  }) async {
    final overlay = Overlay.maybeOf(context, rootOverlay: true);
    if (overlay == null) return null;

    await _precache(context, images);
    if (!context.mounted) return null;

    final key = GlobalKey();
    final entry = OverlayEntry(
      builder: (_) => Positioned(
        // За краем экрана, а не под ним: слой карточки существует и красится,
        // но человек его не видит — иначе снимок сопровождался бы вспышкой
        // чужого экрана поверх текущего.
        top: -size.height - _offscreenGap,
        left: 0,
        child: IgnorePointer(
          child: RepaintBoundary(
            key: key,
            child: MediaQuery(
              // Системный масштаб шрифта на холст не переносится: картинка
              // фиксированного размера, и увеличенный шрифт разорвал бы
              // вёрстку у того, кто его включил, — а получатель увидел бы
              // сломанную карточку, не понимая почему.
              data: MediaQuery.of(context).copyWith(
                textScaler: TextScaler.noScaling,
              ),
              // Картинка всегда тёмная (решение 4 kickoff): она обязана
              // выглядеть одинаково у всех, а не повторять тему устройства.
              child: Theme(
                data: AppTheme.dark,
                child: SizedBox.fromSize(size: size, child: card),
              ),
            ),
          ),
        ),
      ),
    );

    overlay.insert(entry);
    try {
      // Два кадра: на первом поддерево строится и раскладывается, на втором
      // красится. Снимок после одного отдал бы пустой слой.
      await WidgetsBinding.instance.endOfFrame;
      await WidgetsBinding.instance.endOfFrame;

      final boundary =
          key.currentContext?.findRenderObject() as RenderRepaintBoundary?;
      if (boundary == null) return null;

      final image = await boundary.toImage(pixelRatio: pixelRatio);
      try {
        final data = await image.toByteData(format: ui.ImageByteFormat.png);
        return data?.buffer.asUint8List();
      } finally {
        image.dispose();
      }
    } finally {
      entry.remove();
    }
  }

  /// Ждёт картинки [images], не падая на тех, что не доехали.
  ///
  /// Отказ загрузки здесь штатный: логотип живёт по внешней ссылке и в офлайне
  /// не приходит вовсе. Карточка в этом случае рисует монограмму — тем же
  /// путём, что и экраны (`club_logo.dart`).
  Future<void> _precache(BuildContext context, Iterable<String> images) async {
    await Future.wait([
      for (final url in images)
        if (url.isNotEmpty)
          precacheImage(
            NetworkImage(url, headers: AppConfig.clientHeaders),
            context,
            onError: (_, _) {},
          ),
    ]);
  }
}

/// Зазор над экраном, чтобы холст не задел его край ни на одном устройстве.
const _offscreenGap = 100.0;
