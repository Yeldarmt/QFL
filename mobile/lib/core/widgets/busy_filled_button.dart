import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Кнопка действия, которая ждёт ответа сервера, стоя в строке с текстом.
///
/// Два общих для всех таких кнопок правила, и оба неочевидны:
///
/// Пока запрос в полёте, надпись подменяется индикатором **того же размера** —
/// иначе строка, в которой стоит кнопка, дёргается на каждое нажатие. И
/// нажать второй раз нельзя: повторный `POST` фишки или второй `PUT` состава
/// — это два запроса на одно действие пользователя.
///
/// Ширина задаётся явно, потому что тема растягивает кнопки на всю ширину
/// (`Size.fromHeight` в `app_theme.dart`): форм в приложении больше, чем
/// кнопок в строке, и общее правило выбрано под формы. В `Row` бесконечная
/// ширина не просто некрасива — она роняет вёрстку. Переопределяется только
/// ширина: 64 — умолчание Material, высота остаётся общей.
class BusyFilledButton extends StatelessWidget {
  /// Создаёт кнопку с надписью [label].
  const BusyFilledButton({
    required this.label,
    required this.onPressed,
    this.isBusy = false,
    super.key,
  });

  /// Надпись кнопки.
  final String label;

  /// Действие; `null` — выполнить его сейчас нельзя, кнопка погашена.
  final VoidCallback? onPressed;

  /// Запрос в полёте.
  final bool isBusy;

  @override
  Widget build(BuildContext context) => FilledButton(
    style: FilledButton.styleFrom(
      minimumSize: const Size(64, AppSizes.buttonHeight),
    ),
    onPressed: isBusy ? null : onPressed,
    child: isBusy
        ? const SizedBox.square(
            dimension: 16,
            child: CircularProgressIndicator(strokeWidth: 2),
          )
        : Text(label),
  );
}
