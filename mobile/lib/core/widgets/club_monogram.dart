import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Плейсхолдер логотипа клуба: первая буква названия на фирменном цвете.
///
/// Логотипы клубов в репозиторий не кладутся (§11), поэтому плейсхолдер —
/// не временная мера, а основной способ показать клуб.
///
/// Фирменный цвет приходит с бэкенда (`Team.primary_color`), но приходит не
/// всегда: в `season_2026.json` он пуст у всех шестнадцати клубов. Поэтому
/// фолбэк на цвет темы обязателен — без него монограмма была бы невидимой на
/// mock-данных, то есть ровно там, где идёт разработка.
class ClubMonogram extends StatelessWidget {
  /// Создаёт монограмму клуба.
  const ClubMonogram({
    required this.name,
    this.colorHex,
    this.size = 40,
    super.key,
  });

  /// Название клуба — из него берётся буква.
  final String name;

  /// Фирменный цвет клуба в виде `#RRGGBB`; пустой или неразобранный —
  /// монограмма рисуется на цвете темы.
  final String? colorHex;

  /// Сторона квадрата.
  final double size;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final background =
        parseHexColor(colorHex) ?? theme.colorScheme.surfaceContainerHighest;
    // Клубный цвет произволен — от почти чёрного до жёлтого, поэтому цвет
    // буквы считается от фона, а не берётся из темы.
    final foreground =
        ThemeData.estimateBrightnessForColor(background) == Brightness.dark
            ? Colors.white
            : Colors.black;

    return Container(
      width: size,
      height: size,
      alignment: Alignment.center,
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(AppRadius.sm),
      ),
      child: Text(
        _letter,
        style: theme.textTheme.titleMedium?.copyWith(
          color: foreground,
          // Буква масштабируется вместе с квадратом: монограмма стоит и в
          // строке таблицы, и в шапке экрана клуба.
          fontSize: size * 0.45,
        ),
      ),
    );
  }

  /// Буква монограммы. Пустое название даёт пустой квадрат, а не исключение:
  /// клуб без названия — это сбой данных, но не повод ронять экран.
  String get _letter {
    final trimmed = name.trim();
    return trimmed.isEmpty ? '' : trimmed.characters.first.toUpperCase();
  }
}

/// Разбирает цвет вида `#RRGGBB`.
///
/// Возвращает `null` на всём, что не разобралось: цвет приходит из внешнего
/// источника через парсер, и доверять его формату нельзя.
Color? parseHexColor(String? hex) {
  if (hex == null) return null;
  final value = hex.startsWith('#') ? hex.substring(1) : hex;
  if (value.length != 6) return null;
  final parsed = int.tryParse(value, radix: 16);
  return parsed == null ? null : Color(0xFF000000 | parsed);
}
