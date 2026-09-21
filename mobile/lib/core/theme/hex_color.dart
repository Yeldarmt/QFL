import 'package:flutter/material.dart';

/// Разбирает цвет вида `#RRGGBB`.
///
/// Возвращает `null` на всём, что не разобралось: цвета приходят из внешнего
/// источника — фирменный цвет клуба через парсер, цвет зоны таблицы через
/// `/config/` — и доверять их формату нельзя.
Color? parseHexColor(String? hex) {
  if (hex == null) return null;
  final value = hex.startsWith('#') ? hex.substring(1) : hex;
  if (value.length != 6) return null;
  final parsed = int.tryParse(value, radix: 16);
  return parsed == null ? null : Color(0xFF000000 | parsed);
}

/// Цвет текста, читаемый поверх [background].
///
/// Клубный цвет произволен — от почти чёрного до жёлтого, — поэтому цвет букв
/// считается от фона, а не берётся из темы. Здесь, а не в виджете, потому что
/// мест стало два: монограмма клуба и карточка места на поле, где заливкой
/// служит цвет формы.
Color readableOn(Color background) =>
    ThemeData.estimateBrightnessForColor(background) == Brightness.dark
        ? Colors.white
        : Colors.black;
