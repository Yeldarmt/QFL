import 'package:flutter/material.dart';
import 'package:qfl/core/l10n/kazakh_glyphs.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Проба казахских глифов на живом устройстве.
///
/// Экран нужен этапу 8: на iOS и Android проверяют, что ә, ғ, қ, ң, ө, ұ, ү,
/// һ, і отрисованы шрифтом, а не заменены прямоугольниками. Держать его в
/// приложении дешевле, чем каждый раз искать экран с казахским текстом.
class GlyphProbeScreen extends StatelessWidget {
  /// Создаёт экран пробы глифов.
  const GlyphProbeScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.glyphProbeTitle)),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.lg),
        children: [
          Text(l10n.glyphProbeBody, style: theme.textTheme.bodyMedium),
          const SizedBox(height: AppSpacing.xl),
          // Каждое начертание отдельно: variable-шрифт задаёт вес осью `wght`,
          // и если ось не применилась, здесь будут три одинаковые строки.
          for (final style in [
            theme.textTheme.bodyLarge,
            theme.textTheme.titleMedium,
            theme.textTheme.displaySmall,
          ])
            Padding(
              padding: const EdgeInsets.only(bottom: AppSpacing.lg),
              child: Text(KazakhGlyphs.probe, style: style),
            ),
          const Divider(),
          const SizedBox(height: AppSpacing.lg),
          Text(KazakhGlyphs.sentence, style: theme.textTheme.bodyLarge),
        ],
      ),
    );
  }
}
