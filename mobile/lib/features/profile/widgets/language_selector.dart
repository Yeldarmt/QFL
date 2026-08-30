import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/l10n/language_label.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Выбор языка интерфейса: один тап на нужный язык (§3.1).
///
/// Один и тот же виджет стоит и в профиле, и в предложении при первом
/// запуске — иначе переключение языка вело бы себя в двух местах по-разному.
class LanguageSelector extends ConsumerWidget {
  /// Создаёт переключатель языка.
  const LanguageSelector({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final current = ref.watch(languageProvider);
    final l10n = AppL10n.of(context);

    return SegmentedButton<AppLanguage>(
      segments: [
        for (final language in AppLanguage.values)
          ButtonSegment(value: language, label: Text(language.label(l10n))),
      ],
      selected: {current},
      showSelectedIcon: false,
      onSelectionChanged: (selection) =>
          ref.read(languageProvider.notifier).change(selection.single),
    );
  }
}
