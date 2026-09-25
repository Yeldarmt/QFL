import 'package:flutter/material.dart';
import 'package:qfl/core/football/match_result.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/result_badge.dart';

/// Форма последних матчей: до пяти бейджей W/D/L (§2.2).
///
/// Бэкенд отдаёт её строкой вида `WLDWW` (`apps/standings/models.py:31`).
/// Незнакомая буква пропускается, а не показывается как есть: строка приходит
/// от внешнего источника, и её алфавит контрактом не закреплён.
///
/// Сам знак рисует `ResultBadge` из ядра: тот же исход показывает встреча битвы
/// клубов (неделя 12), где он выводится из стороны поля, а не из буквы.
class FormBadges extends StatelessWidget {
  /// Создаёт ряд бейджей формы.
  const FormBadges({required this.form, super.key});

  /// Форма строкой, как её отдаёт API.
  final String? form;

  @override
  Widget build(BuildContext context) {
    final results = (form ?? '').split('').map(MatchResult.parse).nonNulls;

    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (final result in results)
          Padding(
            padding: const EdgeInsets.only(right: AppSpacing.xs),
            child: ResultBadge(result: result),
          ),
      ],
    );
  }
}
