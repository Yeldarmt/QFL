import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_colors.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/app_typography.dart';

/// Сборка [ThemeData] приложения.
///
/// Светлой темы на неделе 3 нет: §8 требует тёмную по умолчанию, а вторая
/// палитра без макетов — это придуманные цвета, которые всё равно переделают.
/// Когда она понадобится, здесь появится `light` рядом с [dark], и виджеты
/// менять не придётся — они уже читают `colorScheme`, а не константы.
abstract final class AppTheme {
  /// Тёмная тема — единственная на этой неделе.
  static ThemeData get dark {
    final colorScheme = const ColorScheme.dark().copyWith(
      primary: AppColors.accent,
      onPrimary: AppColors.onAccent,
      secondary: AppColors.accent,
      onSecondary: AppColors.onAccent,
      surface: AppColors.surface,
      onSurface: AppColors.textPrimary,
      surfaceContainerHighest: AppColors.surfaceRaised,
      onSurfaceVariant: AppColors.textSecondary,
      outline: AppColors.outline,
      outlineVariant: AppColors.outline,
      error: AppColors.error,
      onError: AppColors.onError,
      // Контейнерные роли задаются явно, иначе они приезжают из
      // `ColorScheme.dark()` — стоковыми цветами Material, чужими палитре §8.
      // Виджет, попросивший `errorContainer`, получал бы цвет Material 3
      // посреди нашего тёмного интерфейса, и заметить это можно только
      // глазами на живом экране.
      secondaryContainer: AppColors.surfaceRaised,
      surfaceContainer: AppColors.surface,
      onSecondaryContainer: AppColors.textPrimary,
      surfaceContainerHigh: AppColors.surfaceRaised,
      // Тревожный фон выводится из палитры, а не придумывается: это её же
      // `error`, положенный поверх её же `surface`. Сплошной `error` под
      // текстом кричал бы там, где сообщение объясняет, а не бедствует.
      errorContainer: Color.alphaBlend(
        AppColors.error.withValues(alpha: 0.18),
        AppColors.surface,
      ),
      onErrorContainer: AppColors.textPrimary,
    );

    return ThemeData(
      brightness: Brightness.dark,
      colorScheme: colorScheme,
      scaffoldBackgroundColor: AppColors.background,
      fontFamily: AppTypography.fontFamily,
      textTheme: AppTypography.textTheme,
      appBarTheme: AppBarTheme(
        backgroundColor: AppColors.background,
        foregroundColor: AppColors.textPrimary,
        surfaceTintColor: Colors.transparent,
        centerTitle: false,
        titleTextStyle: AppTypography.textTheme.titleLarge,
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: AppColors.surface,
        indicatorColor: AppColors.surfaceRaised,
        surfaceTintColor: Colors.transparent,
        // Подписи видны всегда: пять разделов недели 3 пользователю ещё
        // незнакомы, и одни иконки читаются гаданием.
        labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
        labelTextStyle: WidgetStateProperty.resolveWith(
          (states) => states.contains(WidgetState.selected)
              ? AppTypography.textTheme.labelMedium
              : AppTypography.textTheme.labelMedium
                  ?.copyWith(color: AppColors.textSecondary),
        ),
        iconTheme: WidgetStateProperty.resolveWith(
          (states) => IconThemeData(
            color: states.contains(WidgetState.selected)
                ? AppColors.accent
                : AppColors.textSecondary,
          ),
        ),
      ),
      cardTheme: CardThemeData(
        color: AppColors.surface,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.md),
        ),
      ),
      dividerTheme: const DividerThemeData(
        color: AppColors.outline,
        thickness: 1,
        space: 1,
      ),
      listTileTheme: const ListTileThemeData(
        iconColor: AppColors.textSecondary,
        textColor: AppColors.textPrimary,
      ),
      bottomSheetTheme: const BottomSheetThemeData(
        backgroundColor: AppColors.surface,
        surfaceTintColor: Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.vertical(
            top: Radius.circular(AppRadius.lg),
          ),
        ),
      ),
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: AppColors.accent,
          foregroundColor: AppColors.onAccent,
          textStyle: AppTypography.textTheme.labelLarge,
          minimumSize: const Size.fromHeight(AppSizes.buttonHeight),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppRadius.md),
          ),
        ),
      ),
      // Контурная кнопка живёт в приложении с недели 3 (билеты и протокол
      // матча), но темы у неё не было: Material 3 подставлял `StadiumBorder` и
      // свою высоту — то есть единственная кнопка приложения со скруглением
      // мимо шкалы `AppRadius`. Найдено `ds-parity` этапа 9, когда та же
      // кнопка встала на экран блокировки устаревшей версии и оказалась там
      // заметно слабее любой другой кнопки-действия. Третий случай той же
      // болезни после `dialogTheme` и `inputDecorationTheme` ниже.
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: AppColors.accent,
          textStyle: AppTypography.textTheme.labelLarge,
          // Высота из шкалы, ширина — по содержимому: в списке фактов матча
          // ссылка стоит по ширине текста, а на весь экран её растягивает то
          // место, которому это нужно. У залитой кнопки ниже наоборот
          // (`Size.fromHeight` = бесконечная ширина): она всегда главное
          // действие экрана и всегда во всю ширину.
          minimumSize: const Size(0, AppSizes.buttonHeight),
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(AppRadius.md),
          ),
        ),
      ),
      // Первый диалог в приложении появился на неделе 6 (подтверждение ухода с
      // несохранёнными правками). Без темы он берёт радиус 28 и `headlineSmall`
      // из умолчаний Material — то есть скругление мимо шкалы `AppRadius` и
      // единственный в интерфейсе размер заголовка, которого нет в типографике.
      dialogTheme: DialogThemeData(
        backgroundColor: AppColors.surface,
        surfaceTintColor: Colors.transparent,
        titleTextStyle: AppTypography.textTheme.titleMedium,
        contentTextStyle: AppTypography.textTheme.bodyMedium,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.lg),
        ),
      ),
      // Пять полей ввода недель 3–6 (вход по телефону — два, вступление в
      // лигу, создание лиги, название команды) до недели 7 рендерились
      // умолчаниями Material: подчёркивание вместо рамки, фон в цвет
      // родителя, метка и подсказка стоковых оттенков — то есть мимо палитры
      // §8. Долг недели 6, снятый на этапе 1 недели 7.
      //
      // Фон — `surfaceRaised`, а не `surface`: поле стоит и на фоне экрана
      // (вход, вступление по коду), и внутри модального листа, у которого
      // поверхность как раз `surface`, — на равном тоне поле там исчезло бы.
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AppColors.surfaceRaised,
        // Рамка одна на все состояния, кроме фокуса и ошибки: скачок толщины
        // на касании дёргает разметку строки, а её высота у поля с меткой и
        // подсказкой и без того меняется.
        border: _inputBorder(AppColors.outline),
        enabledBorder: _inputBorder(AppColors.outline),
        focusedBorder: _inputBorder(AppColors.accent),
        errorBorder: _inputBorder(AppColors.error),
        focusedErrorBorder: _inputBorder(AppColors.error),
        disabledBorder: _inputBorder(AppColors.outline),
        labelStyle: AppTypography.textTheme.bodyMedium
            ?.copyWith(color: AppColors.textSecondary),
        // Метка в фокусе — акцентом, как и рамка: иначе подпись «Телефон»
        // остаётся серой над золотой рамкой, и активное поле выглядит
        // наполовину активным.
        floatingLabelStyle: AppTypography.textTheme.bodyMedium
            ?.copyWith(color: AppColors.accent),
        hintStyle: AppTypography.textTheme.bodyMedium
            ?.copyWith(color: AppColors.textSecondary),
        helperStyle: AppTypography.textTheme.bodySmall
            ?.copyWith(color: AppColors.textSecondary),
        errorStyle: AppTypography.textTheme.bodySmall
            ?.copyWith(color: AppColors.error),
        contentPadding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.lg,
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(
          foregroundColor: AppColors.accent,
          textStyle: AppTypography.textTheme.labelLarge,
        ),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: SegmentedButton.styleFrom(
          backgroundColor: AppColors.surface,
          foregroundColor: AppColors.textSecondary,
          selectedBackgroundColor: AppColors.accent,
          selectedForegroundColor: AppColors.onAccent,
          side: const BorderSide(color: AppColors.outline),
          textStyle: AppTypography.textTheme.labelLarge,
        ),
      ),
      chipTheme: ChipThemeData(
        backgroundColor: AppColors.surface,
        // Material 3 берёт цвет выбранного чипа из `secondaryContainer`, а он
        // в дефолтной тёмной схеме зелёный — тот самый диапазон, который на
        // экране «Таблица» занят зонами (решение по палитре от 2026-08-29).
        // Выбранная позиция ленты поэтому красится акцентом явно.
        selectedColor: AppColors.accent,
        side: const BorderSide(color: AppColors.outline),
        labelStyle: AppTypography.textTheme.labelLarge
            ?.copyWith(color: AppColors.textSecondary),
        secondaryLabelStyle: AppTypography.textTheme.labelLarge
            ?.copyWith(color: AppColors.onAccent),
        // Галочка в чипе ленты лишняя: выбран ровно один, и его видно цветом,
        // а из-за галочки чипы прыгают по ширине при переключении.
        showCheckmark: false,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
      ),
      tooltipTheme: TooltipThemeData(
        // Material 3 берёт подложку подсказки из `inverseSurface`, а он в
        // тёмной схеме светлый — подсказка выходила белой плашкой посреди
        // тёмного интерфейса. Задаётся явно, а не подкруткой inverseSurface:
        // тот участвует и в других ролях.
        decoration: BoxDecoration(
          color: AppColors.surfaceRaised,
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        textStyle: AppTypography.textTheme.bodySmall
            ?.copyWith(color: AppColors.textPrimary),
      ),
      snackBarTheme: SnackBarThemeData(
        backgroundColor: AppColors.surfaceRaised,
        contentTextStyle: AppTypography.textTheme.bodyMedium,
        behavior: SnackBarBehavior.floating,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
      ),
    );
  }

  /// Рамка поля ввода цвета [color].
  ///
  /// Функцией, а не шестью литералами: у `InputDecorationTheme` шесть слотов
  /// рамки (обычная, включённая, в фокусе, ошибка, ошибка в фокусе,
  /// отключённая), и копия конструктора в каждом означала бы, что радиус поля
  /// однажды разъедется сам с собой.
  static OutlineInputBorder _inputBorder(Color color) => OutlineInputBorder(
        borderRadius: BorderRadius.circular(AppRadius.md),
        borderSide: BorderSide(color: color),
      );
}
