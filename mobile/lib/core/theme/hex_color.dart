import 'dart:ui';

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
