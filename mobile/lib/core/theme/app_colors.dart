import 'package:flutter/material.dart';

/// Палитра приложения — единственное место, где цвет записан числом.
///
/// В виджетах цвета берутся из `Theme.of(context).colorScheme`, а не отсюда
/// напрямую (CLAUDE.md): эти константы существуют, чтобы собрать [ColorScheme],
/// и меняются только здесь.
///
/// Тёмная тема — по умолчанию (§8). Акцент выбран не по вкусу, а по остатку:
/// зоны турнирной таблицы уже заняли зелёный, синий и красный
/// (`apps/standings/management/commands/setup_standing_zones.py:22-41` —
/// `#0B7A3B`, `#1B7F5A`, `#2E6DB4`, `#B23A3A`), и акцент из тех же диапазонов
/// сливался бы с зонами на экране «Таблица».
abstract final class AppColors {
  /// Фон приложения.
  static const background = Color(0xFF0E1116);

  /// Поверхность карточек и листов — на тон светлее фона.
  static const surface = Color(0xFF171C22);

  /// Поверхность, приподнятая над [surface]: выделенная строка, активный таб.
  static const surfaceRaised = Color(0xFF212932);

  /// Разделители и обводки.
  static const outline = Color(0xFF2C3540);

  /// Фирменный акцент — золото.
  static const accent = Color(0xFFF5C04E);

  /// Текст и иконки поверх [accent]. Тёмный: золото — светлый цвет.
  static const onAccent = Color(0xFF241B00);

  /// Основной текст.
  static const textPrimary = Color(0xFFE8EAED);

  /// Второстепенный текст: подписи, метаданные, неактивные табы.
  static const textSecondary = Color(0xFF9AA4B2);

  /// Победа в форме последних матчей.
  ///
  /// Зелёный светлее зон таблицы (`#0B7A3B`, `#1B7F5A`): бейдж формы стоит в
  /// той же строке, что и полоска зоны, и одинаковый оттенок читался бы как
  /// продолжение зоны.
  static const win = Color(0xFF2E9E63);

  /// Ничья.
  static const draw = Color(0xFF5A6673);

  /// Жёлтая карточка в таймлайне матча.
  ///
  /// Отдельным цветом, а не [accent]: акцент — цвет действия, и карточка
  /// судьи, окрашенная в него, читалась бы как элемент управления. Красная
  /// карточка берёт [error] — там цвет и смысл совпадают.
  static const yellowCard = Color(0xFFE3B341);

  /// Ошибки и разрушающие действия.
  static const error = Color(0xFFE5534B);

  /// Текст поверх [error].
  static const onError = Color(0xFF2A0A08);
}
