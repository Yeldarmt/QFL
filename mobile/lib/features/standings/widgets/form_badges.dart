import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_colors.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/scale_badge.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Форма последних матчей: до пяти бейджей W/D/L (§2.2).
///
/// Бэкенд отдаёт её строкой вида `WLDWW` (`apps/standings/models.py:31`).
/// Незнакомая буква пропускается, а не показывается как есть: строка приходит
/// от внешнего источника, и её алфавит контрактом не закреплён.
class FormBadges extends StatelessWidget {
  /// Создаёт ряд бейджей формы.
  const FormBadges({required this.form, super.key});

  /// Форма строкой, как её отдаёт API.
  final String? form;

  @override
  Widget build(BuildContext context) {
    final results = (form ?? '').split('').map(_Result.parse).nonNulls;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (final result in results)
          Padding(
            padding: const EdgeInsets.only(right: AppSpacing.xs),
            child: _Badge(result: result),
          ),
      ],
    );
  }
}

enum _Result {
  win,
  draw,
  loss;

  static _Result? parse(String letter) => switch (letter.toUpperCase()) {
        'W' => _Result.win,
        'D' => _Result.draw,
        'L' => _Result.loss,
        _ => null,
      };

  Color get color => switch (this) {
        _Result.win => AppColors.win,
        _Result.draw => AppColors.draw,
        _Result.loss => AppColors.error,
      };

  /// Буква на бейдже — международная запись, одинаковая во всех локалях.
  String letter(AppL10n l10n) => switch (this) {
        _Result.win => l10n.formLetterWin,
        _Result.draw => l10n.formLetterDraw,
        _Result.loss => l10n.formLetterLoss,
      };

  /// Подпись для скринридера: буква на слух ничего не значит.
  String label(AppL10n l10n) => switch (this) {
        _Result.win => l10n.formWin,
        _Result.draw => l10n.formDraw,
        _Result.loss => l10n.formLoss,
      };
}

class _Badge extends StatelessWidget {
  const _Badge({required this.result});

  final _Result result;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    // Общим `ScaleBadge`, а не своей копией: тот же знак показывает сложность
    // соперника, и две копии одного рецепта разошлись бы при первой правке.
    // Цвет букв теперь считается от заливки общим правилом (`readableOn`), а не
    // зашит белым, — на нынешней тройке цветов оно даёт те же белые буквы, то
    // есть таблица выглядит как прежде. Размер берётся у `labelSmall` вместо
    // прежнего ручного `fontSize: 10`.
    return ScaleBadge(
      value: result.letter(l10n),
      color: result.color,
      semanticsLabel: result.label(l10n),
    );
  }
}
