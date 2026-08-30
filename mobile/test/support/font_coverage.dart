import 'dart:typed_data';

import 'package:flutter/widgets.dart';

/// Проверка того, что в шрифте есть нужные символы.
///
/// Читается таблица `cmap` — карта «кодпоинт → глиф». Разбор минимальный:
/// нужен ответ про полтора десятка казахских букв, а не полноценный парсер
/// шрифтов, ради которого пришлось бы тянуть зависимость.
///
/// Смысл проверки — регресс: §10 требует, чтобы ә, ғ, қ, ң, ө, ұ, ү, һ, і
/// отрисовались на устройствах, и подмена файла шрифта должна падать здесь,
/// а не всплывать на этапе 8 прямоугольниками на экране.
class FontCoverage {
  FontCoverage._(this._codePoints);

  /// Разбирает шрифт из его байтов.
  factory FontCoverage.parse(Uint8List bytes) {
    final data = ByteData.sublistView(bytes);
    final cmapOffset = _findTable(data, 'cmap');
    if (cmapOffset == null) {
      throw const FormatException('в шрифте нет таблицы cmap');
    }
    return FontCoverage._(_readCmap(data, cmapOffset));
  }

  final Set<int> _codePoints;

  /// Есть ли в шрифте глиф для этого символа.
  bool covers(String character) =>
      _codePoints.contains(character.runes.single);

  /// Символы из [characters], для которых глифа нет.
  List<String> missingFrom(String characters) =>
      characters.characters.where((c) => !covers(c)).toList();

  /// Смещение таблицы с четырёхбуквенным тегом.
  static int? _findTable(ByteData data, String tag) {
    final numTables = data.getUint16(4);
    for (var i = 0; i < numTables; i++) {
      final record = 12 + i * 16;
      final name = String.fromCharCodes(
        List.generate(4, (j) => data.getUint8(record + j)),
      );
      if (name == tag) return data.getUint32(record + 8);
    }
    return null;
  }

  /// Кодпоинты из всех разобранных подтаблиц cmap.
  static Set<int> _readCmap(ByteData data, int cmapOffset) {
    final result = <int>{};
    final numSubtables = data.getUint16(cmapOffset + 2);

    for (var i = 0; i < numSubtables; i++) {
      final record = cmapOffset + 4 + i * 8;
      final subtable = cmapOffset + data.getUint32(record + 4);
      switch (data.getUint16(subtable)) {
        case 4:
          _readFormat4(data, subtable, result);
        case 12:
          _readFormat12(data, subtable, result);
        // Прочие форматы пропускаются: у шрифта их несколько, и разобранных
        // двух достаточно, чтобы ответить про кириллицу.
      }
    }

    if (result.isEmpty) {
      throw const FormatException(
        'ни одной подтаблицы cmap формата 4 или 12 — покрытие не проверить',
      );
    }
    return result;
  }

  /// Формат 4: диапазоны в BMP, основной формат для кириллицы.
  static void _readFormat4(ByteData data, int offset, Set<int> out) {
    final segCount = data.getUint16(offset + 6) ~/ 2;
    final endCodes = offset + 14;
    final startCodes = endCodes + segCount * 2 + 2;

    for (var seg = 0; seg < segCount; seg++) {
      final end = data.getUint16(endCodes + seg * 2);
      final start = data.getUint16(startCodes + seg * 2);
      // 0xFFFF замыкает таблицу и настоящим символом не является.
      if (start == 0xFFFF) continue;
      for (var code = start; code <= end && code != 0xFFFF; code++) {
        out.add(code);
      }
    }
  }

  /// Формат 12: группы за пределами BMP и полные покрытия.
  static void _readFormat12(ByteData data, int offset, Set<int> out) {
    final groups = data.getUint32(offset + 12);
    for (var g = 0; g < groups; g++) {
      final group = offset + 16 + g * 12;
      final start = data.getUint32(group);
      final end = data.getUint32(group + 4);
      // Группа может покрывать тысячи кодпоинтов; кириллица лежит в BMP,
      // и разворачивать хвост за его пределами незачем.
      final limit = end > 0xFFFF ? 0xFFFF : end;
      for (var code = start; code <= limit; code++) {
        out.add(code);
      }
    }
  }
}
