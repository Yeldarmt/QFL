import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Заголовок секции списка с необязательным счётчиком справа.
///
/// В ядре, а не в поле состава: заголовок пишут четыре места в двух фичах —
/// собранное поле, собираемое (`AssemblyField`) и обе секции экрана очков.
/// Пока он жил в `squad_field.dart`, экран очков тянул поле состава целиком
/// ради одной строки, а вторая копия разошлась бы с первой в размере шрифта
/// раньше, чем это заметили бы.
class SectionTitle extends StatelessWidget {
  /// Создаёт заголовок секции со своими полями по бокам.
  const SectionTitle({required this.title, this.trailing, super.key})
    : _inset = true;

  /// Заголовок для списка, который держит поля сам.
  ///
  /// Ровно из-за отсутствия этого варианта экран настроек пушей (неделя 7)
  /// написал заголовки своим `Text`, удвоив число ручных определений с двух до
  /// четырёх: `ListView` там уже с `padding`, и китовый заголовок добавлял
  /// вторые поля поверх первых. Разница между вариантами — только в них.
  const SectionTitle.inList({required this.title, this.trailing, super.key})
    : _inset = false;

  /// Текст заголовка.
  final String title;

  /// Счётчик справа; `null` — его нет.
  final String? trailing;

  /// Держит ли заголовок поля по бокам сам.
  final bool _inset;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final trailing = this.trailing;

    return Padding(
      padding: EdgeInsets.fromLTRB(
        _inset ? AppSpacing.lg : 0,
        AppSpacing.sm,
        _inset ? AppSpacing.lg : 0,
        0,
      ),
      child: Row(
        children: [
          // `header: true` — жест «следующий заголовок» в TalkBack и VoiceOver.
          // Без него экран для скринридера — сплошной список без структуры; у
          // шапок листов такая пометка есть, у заголовков секций не было ни в
          // одной из пяти ручных копий (найдено ds-parity перед PR).
          Expanded(
            child: Semantics(
              header: true,
              child: Text(title, style: theme.textTheme.titleSmall),
            ),
          ),
          if (trailing != null)
            Text(
              trailing,
              style: theme.textTheme.labelMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
        ],
      ),
    );
  }
}
