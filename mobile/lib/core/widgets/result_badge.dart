import 'package:flutter/material.dart';
import 'package:qfl/core/football/match_result.dart';
import 'package:qfl/core/theme/app_colors.dart';
import 'package:qfl/core/widgets/scale_badge.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Знак исхода: W/D/L на цвете результата.
///
/// Общим `ScaleBadge`, а не своей копией: тот же знак показывает сложность
/// соперника, и две копии одного рецепта разошлись бы при первой правке. Цвет
/// букв считается от заливки общим правилом (`readableOn`), а не зашит белым.
///
/// В ядре, потому что знак рисуют две фичи: форма клуба в таблице сезона и
/// встреча битвы клубов. Разбор буквы и смысл исхода — в `MatchResult`.
class ResultBadge extends StatelessWidget {
  /// Создаёт знак исхода [result].
  const ResultBadge({required this.result, super.key});

  /// Что показать: победа, ничья, поражение.
  final MatchResult result;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return ScaleBadge(
      value: _letter(l10n),
      color: _color,
      semanticsLabel: _label(l10n),
    );
  }

  Color get _color => switch (result) {
    MatchResult.win => AppColors.win,
    MatchResult.draw => AppColors.draw,
    MatchResult.loss => AppColors.error,
  };

  /// Буква на знаке — международная запись, одинаковая во всех локалях.
  String _letter(AppL10n l10n) => switch (result) {
    MatchResult.win => l10n.formLetterWin,
    MatchResult.draw => l10n.formLetterDraw,
    MatchResult.loss => l10n.formLetterLoss,
  };

  /// Подпись для скринридера: буква на слух ничего не значит.
  String _label(AppL10n l10n) => switch (result) {
    MatchResult.win => l10n.formWin,
    MatchResult.draw => l10n.formDraw,
    MatchResult.loss => l10n.formLoss,
  };
}
