import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/l10n/kazakh_glyphs.dart';
import 'package:qfl/core/theme/app_typography.dart';

import '../../support/font_coverage.dart';

void main() {
  group('шрифт приложения', () {
    late FontCoverage coverage;

    setUpAll(() {
      final bytes = File('assets/fonts/Inter-Variable.ttf').readAsBytesSync();
      coverage = FontCoverage.parse(Uint8List.fromList(bytes));
    });

    test('покрывает казахские буквы, обе кассы', () {
      // Именно эти девять пар проверяет DoD недели (§10): без них казахский
      // интерфейс выйдет с прямоугольниками вместо букв.
      expect(coverage.missingFrom(KazakhGlyphs.probe), isEmpty);
    });

    test('покрывает фразу пробы целиком', () {
      expect(coverage.missingFrom(KazakhGlyphs.sentence), isEmpty);
    });

    test('покрывает кириллицу и латиницу интерфейса', () {
      expect(coverage.missingFrom('АаБбЯяAaZz0123456789 ·—'), isEmpty);
    });

    test('отличает отсутствующий глиф от присутствующего', () {
      // Без этой проверки все тесты выше прошли бы и на разборе, который
      // считает покрытым что угодно: пустой ответ `missingFrom` сам по себе
      // ничего не доказывает.
      expect(coverage.missingFrom('漢'), ['漢']);
      expect(coverage.covers('ә'), isTrue);
    });
  });

  group('типографика', () {
    test('каждый стиль задаёт ось wght, а не только fontWeight', () {
      // Inter подключён одним variable-файлом. Без FontVariation движок берёт
      // дефолтный инстанс, и весь текст выходит Regular — при этом ни анализ,
      // ни тесты, ни вёрстка не ломаются, расходится только начертание.
      final styles = [
        AppTypography.textTheme.displaySmall,
        AppTypography.textTheme.titleLarge,
        AppTypography.textTheme.titleMedium,
        AppTypography.textTheme.titleSmall,
        AppTypography.textTheme.bodyLarge,
        AppTypography.textTheme.bodyMedium,
        AppTypography.textTheme.bodySmall,
        AppTypography.textTheme.labelLarge,
        AppTypography.textTheme.labelMedium,
        AppTypography.textTheme.labelSmall,
      ];

      for (final style in styles) {
        final axis = style!.fontVariations
            ?.firstWhere((variation) => variation.axis == 'wght');
        expect(
          axis?.value,
          style.fontWeight!.value.toDouble(),
          reason: 'ось wght должна совпадать с fontWeight стиля $style',
        );
      }
    });

    test('стили собраны на подключённом шрифте, а не на системном', () {
      expect(AppTypography.textTheme.bodyLarge?.fontFamily, 'Inter');
      expect(
        AppTypography.interStyle(
          fontSize: 16,
          fontWeight: FontWeight.w700,
          height: 1.5,
        ).fontFamily,
        AppTypography.fontFamily,
      );
    });
  });
}
