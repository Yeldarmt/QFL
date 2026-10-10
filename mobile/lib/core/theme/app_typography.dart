import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_colors.dart';

/// Типографика на подключённом Inter.
///
/// Стили берутся из `Theme.of(context).textTheme`, а не собираются в виджетах
/// (CLAUDE.md). Здесь же лежит единственный способ задать начертание, который
/// работает с variable-шрифтом, — [interStyle].
abstract final class AppTypography {
  /// Семейство из `pubspec.yaml`. Фолбэка нет намеренно: если шрифт не
  /// подключился, это должно быть видно сразу, а не маскироваться системным.
  static const fontFamily = 'Inter';

  /// Стиль на Inter нужного начертания.
  ///
  /// `fontVariations` обязателен: Inter подключён одним variable-файлом, и без
  /// явной оси `wght` движок берёт дефолтный инстанс — весь текст выходит
  /// Regular, а `fontWeight` молча ни на что не влияет. `fontWeight` при этом
  /// тоже проставляется: по нему Flutter подбирает fallback-шрифт, если глифа
  /// в Inter не окажется.
  static TextStyle interStyle({
    required double fontSize,
    required FontWeight fontWeight,
    required double height,
    double letterSpacing = 0,
    Color color = AppColors.textPrimary,
  }) =>
      TextStyle(
        fontFamily: fontFamily,
        fontSize: fontSize,
        fontWeight: fontWeight,
        fontVariations: [FontVariation('wght', fontWeight.value.toDouble())],
        height: height,
        letterSpacing: letterSpacing,
        color: color,
      );

  /// Набор стилей приложения.
  ///
  /// Заполнены только те роли Material, которыми пользуются экраны недели 3;
  /// остальные наследуются от базовой темы и уточняются, когда понадобятся.
  static TextTheme get textTheme => TextTheme(
        // Счёт матча и прочие крупные числа.
        displaySmall: interStyle(
          fontSize: 32,
          fontWeight: FontWeight.w700,
          height: 1.2,
        ),
        // Заголовок экрана.
        titleLarge: interStyle(
          fontSize: 22,
          fontWeight: FontWeight.w600,
          height: 1.27,
        ),
        // Заголовок карточки или секции.
        titleMedium: interStyle(
          fontSize: 17,
          fontWeight: FontWeight.w600,
          height: 1.29,
        ),
        // Название клуба в строке таблицы.
        titleSmall: interStyle(
          fontSize: 15,
          fontWeight: FontWeight.w600,
          height: 1.33,
        ),
        // Основной текст.
        bodyLarge: interStyle(
          fontSize: 16,
          fontWeight: FontWeight.w400,
          height: 1.5,
        ),
        // Основной текст плотных списков.
        bodyMedium: interStyle(
          fontSize: 14,
          fontWeight: FontWeight.w400,
          height: 1.43,
        ),
        // Метаданные: время, тур, статус.
        bodySmall: interStyle(
          fontSize: 13,
          fontWeight: FontWeight.w400,
          height: 1.38,
          color: AppColors.textSecondary,
        ),
        // Текст кнопок.
        labelLarge: interStyle(
          fontSize: 15,
          fontWeight: FontWeight.w600,
          height: 1.2,
        ),
        // Подписи табов нижней навигации.
        labelMedium: interStyle(
          fontSize: 11,
          fontWeight: FontWeight.w500,
          height: 1.27,
          letterSpacing: 0.2,
        ),
        // Подписи чипов и бейджей.
        labelSmall: interStyle(
          fontSize: 11,
          fontWeight: FontWeight.w600,
          height: 1.27,
          letterSpacing: 0.4,
          color: AppColors.textSecondary,
        ),
      );

  /// «QFL» на экране загрузки: знак, а не заголовок — плотнее и с разрядкой,
  /// как надпись в знаке на холсте (`mobile/tool/brand/`).
  static TextStyle get launchTitle => interStyle(
        fontSize: 32,
        fontWeight: FontWeight.w800,
        height: 1.2,
        letterSpacing: 1.2,
      );

  /// Подпись под [launchTitle]: капсом (капс — в самой строке ARB) с широкой
  /// разрядкой, второстепенным цветом.
  static TextStyle get launchTagline => interStyle(
        fontSize: 11,
        fontWeight: FontWeight.w600,
        height: 1.27,
        letterSpacing: 2.4,
        color: AppColors.textSecondary,
      );
}
