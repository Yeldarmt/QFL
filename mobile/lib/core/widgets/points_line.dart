import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Слагаемое итога тура: подпись слева, число справа.
///
/// Общий виджет у экрана расшифровки и у карточки шеринга: картинка обязана
/// показывать те же слагаемые тем же видом, что и экран, с которого сделана, —
/// иначе спор об очках начинался бы с расхождения двух наших же представлений.
///
/// В ядре, а не в `features/fantasy/`, по той же причине, что `Armband` и
/// `NoticeCard`: строку рисуют две фичи — расшифровка очков и шеринг, — а
/// виджет, спрятанный в одной из них, вторая обходила бы своей копией.
///
/// От `FactRow` отличается назначением и плотностью: тот показывает факт
/// справочника и несёт собственные поля экрана, этот стоит внутри карточки,
/// поля которой заданы снаружи.
class PointsLine extends StatelessWidget {
  /// Создаёт строку слагаемого.
  const PointsLine({
    required this.title,
    required this.value,
    this.emphasized = false,
    super.key,
  });

  /// Подпись слагаемого.
  final String title;

  /// Значение — число со знаком или без, отформатированное по локали.
  final String value;

  /// Строка итога: крупнее остальных.
  final bool emphasized;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final style = emphasized
        ? theme.textTheme.titleMedium
        : theme.textTheme.bodyMedium;

    return Padding(
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
      child: Row(
        children: [
          Expanded(child: Text(title, style: style)),
          Text(value, style: style),
        ],
      ),
    );
  }
}
