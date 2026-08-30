import 'dart:io';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/l10n/kazakh_glyphs.dart';
import 'package:qfl/core/theme/app_typography.dart';

/// Ширина строки, отрисованной этим стилем.
double widthOf(TextStyle style) {
  final painter = TextPainter(
    text: TextSpan(text: KazakhGlyphs.probe, style: style),
    textDirection: TextDirection.ltr,
  )..layout();
  return painter.width;
}

void main() {
  setUpAll(() async {
    // Тестовое окружение не грузит шрифты приложения само: без этого замеры
    // пошли бы по подставному шрифту, у которого все начертания одинаковы,
    // и тест был бы зелёным независимо от того, работает ось `wght`.
    final loader = FontLoader(AppTypography.fontFamily)
      ..addFont(
        File('assets/fonts/Inter-Variable.ttf')
            .readAsBytes()
            .then((bytes) => bytes.buffer.asByteData()),
      );
    await loader.load();
  });

  group('ось wght variable-шрифта', () {
    test('разный вес при одном размере даёт разную ширину строки', () {
      // Объективная замена «посмотреть на скриншот»: у Inter более жирное
      // начертание шире, поэтому если ось не применилась и движок взял
      // дефолтный инстанс, все три ширины совпадут до пикселя.
      final widths = [
        for (final weight in [
          FontWeight.w400,
          FontWeight.w600,
          FontWeight.w700,
        ])
          widthOf(
            AppTypography.interStyle(
              fontSize: 16,
              fontWeight: weight,
              height: 1.5,
            ),
          ),
      ];

      expect(
        widths.toSet(),
        hasLength(3),
        reason: 'ширины $widths совпали — ось wght не применилась',
      );
      expect(widths[0], lessThan(widths[1]));
      expect(widths[1], lessThan(widths[2]));
    });

    test('стили темы различаются начертанием, а не только размером', () {
      // Претензия чекера была именно к средней строке экрана пробы: она
      // выглядела как Regular. Сравниваются стили, приведённые к одному
      // кеглю, — иначе разницу давал бы размер, а не вес.
      final theme = AppTypography.textTheme;
      final normalized = [
        theme.bodyLarge!, // w400 — первая строка пробы
        theme.titleMedium!, // w600 — средняя, спорная
        theme.displaySmall!, // w700 — третья
      ].map((style) => widthOf(style.copyWith(fontSize: 16))).toList();

      expect(
        normalized.toSet(),
        hasLength(3),
        reason: 'ширины $normalized совпали — начертания одинаковы',
      );
      expect(normalized[0], lessThan(normalized[1]));
      expect(normalized[1], lessThan(normalized[2]));
    });
  });
}
