import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Пояснение нижним листом: на экране оно не стоит текстом, чтобы не уводить
/// содержимое за экран. Общий для «Сложности соперника» и «Битвы клубов».
Future<void> showExplanationSheet(
  BuildContext context, {
  required String title,
  required String body,
}) => showModalBottomSheet<void>(
  context: context,
  useSafeArea: true,
  // Без этого лист ограничен 9/16 экрана, и казахский текст при крупном
  // шрифте на 360 dp в него не влезал.
  isScrollControlled: true,
  builder: (context) {
    final theme = Theme.of(context);

    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Semantics(
            header: true,
            child: Text(title, style: theme.textTheme.titleMedium),
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(body, style: theme.textTheme.bodyMedium),
        ],
      ),
    );
  },
);
