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

/// Цвет клуба для заливки: фирменный, а если его нет — нейтральный из темы.
///
/// Функцией, а не `?? ...` у каждого вызывающего: запасной цвет выбирают три
/// места (монограмма клуба, карточка места на поле и строка списка состава), и
/// разъехаться им нельзя — на одном экране это был бы один и тот же клуб
/// разного цвета. Цвет приходит из внешнего источника и законно бывает пустым.
Color clubColor(BuildContext context, String? hex) =>
    parseHexColor(hex) ?? Theme.of(context).colorScheme.surfaceContainerHighest;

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

/// Цвет текста на заливке [background] с контрастом не ниже 4,5:1.
///
/// Отличается от [readableOn] тем, что выбирает белый или чёрный по настоящему
/// контрасту WCAG, а не по порогу яркости: на средних заливках вроде красного
/// `#F03E3E` порог даёт белый с контрастом 4,4:1, а чёрный читается лучше.
/// Из двух цветов один всегда даёт не меньше 4,58:1, поэтому правило не
/// зависит от того, какие цвета администратор задал шкале в `/config/`.
Color readableOnFill(Color background) {
  final luminance = background.computeLuminance();
  final withWhite = 1.05 / (luminance + 0.05);
  final withBlack = (luminance + 0.05) / 0.05;
  return withWhite > withBlack ? Colors.white : Colors.black;
}
