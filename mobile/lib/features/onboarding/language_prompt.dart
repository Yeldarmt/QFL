import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/profile/widgets/language_selector.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Предложение сменить язык при первом запуске (§3.1).
///
/// Интерфейс уже казахский — независимо от языка системы, — и предложение
/// лишь показывает, что язык переключается. Оно приходит поверх работающего
/// приложения, а не вместо него: список открывается после первого кадра, когда
/// интерфейс под ним уже отрисован. Показывается один раз, отметка о показе
/// живёт в настройках.
///
/// Форма выбрана живым сравнением с плашкой сверху (решение от 2026-08-29):
/// плашку легко пролистать мимо, а первый запуск — единственный момент, когда
/// показать выбор языка обязательно.
class LanguagePromptHost extends ConsumerStatefulWidget {
  /// Оборачивает [child] предложением сменить язык.
  const LanguagePromptHost({required this.child, super.key});

  /// Интерфейс приложения, поверх которого показывается предложение.
  final Widget child;

  @override
  ConsumerState<LanguagePromptHost> createState() => _LanguagePromptHostState();
}

class _LanguagePromptHostState extends ConsumerState<LanguagePromptHost> {
  bool _shown = false;

  @override
  Widget build(BuildContext context) {
    if (ref.watch(languagePromptPendingProvider)) {
      // Во время build открывать модальный маршрут нельзя — только следующим
      // кадром.
      WidgetsBinding.instance.addPostFrameCallback((_) => _show());
    }
    return widget.child;
  }

  Future<void> _show() async {
    // Кадров может быть много, а предложение — одно.
    if (_shown || !mounted) return;
    _shown = true;

    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => const _LanguagePromptSheet(),
    );
    if (mounted) {
      await ref.read(languagePromptPendingProvider.notifier).markSeen();
    }
  }
}

/// Список языков поверх интерфейса.
class _LanguagePromptSheet extends ConsumerWidget {
  const _LanguagePromptSheet();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final current = ref.watch(languageProvider);
    final system = AppLanguage.ofSystem();

    return SafeArea(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // Заголовок помечен для скринридера как заголовок, чтобы по листу
            // можно было ориентироваться, а не слушать его подряд.
            //
            // Именем маршрута он при этом НЕ объявляется: имя листу ставит сам
            // Flutter (`material/bottom_sheet.dart:788`), и на macOS с iOS оно
            // пустое by design (`:722`) — отсюда предупреждение движка
            // «self-labelled route... missing the label» в вебе на маке.
            // Дочерний `namesRoute` его не снимает: ветка проверки, которая
            // смотрит на детей, до этого случая не доходит.
            Semantics(
              header: true,
              child: Text(
                l10n.languagePromptTitle,
                style: theme.textTheme.titleLarge,
              ),
            ),
            const SizedBox(height: AppSpacing.sm),
            Text(l10n.languagePromptBody, style: theme.textTheme.bodyMedium),
            // Предложение должно быть понятно тому, кому адресовано: интерфейс
            // при первом запуске казахский независимо от языка системы (§3.1),
            // и человек с русским телефоном иначе видит только незнакомый
            // текст — «явным» такое предложение не назовёшь.
            //
            // Сравнивается с ТЕКУЩИМ языком, а не с казахским: стоит выбрать в
            // этом же листе русский — и дубль станет копией строки выше.
            // Незнакомый системный язык `ofSystem()` сводит к казахскому, то
            // есть второй строки не будет, а не будет строки на языке, которого
            // в приложении нет.
            if (system != current) ...[
              const SizedBox(height: AppSpacing.sm),
              Text(
                lookupAppL10n(Locale(system.code)).languagePromptBody,
                style: theme.textTheme.bodySmall,
              ),
            ],
            const SizedBox(height: AppSpacing.xl),
            const LanguageSelector(),
            const SizedBox(height: AppSpacing.xl),
            FilledButton(
              onPressed: () => Navigator.of(context).pop(),
              child: Text(l10n.languagePromptConfirm),
            ),
          ],
        ),
      ),
    );
  }
}
