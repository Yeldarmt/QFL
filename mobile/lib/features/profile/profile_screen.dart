import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/profile/widgets/language_selector.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Профиль.
///
/// До недели 6 здесь живёт только язык интерфейса: аккаунт, регистрация и
/// настройки уведомлений приезжают вместе с онбордингом. Переключатель стоит
/// здесь, а не в шапке экранов, чтобы на неделе 6 ему не пришлось переезжать.
class ProfileScreen extends ConsumerWidget {
  /// Создаёт экран профиля.
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.profileTitle)),
      body: ListView(
        padding: const EdgeInsets.all(AppSpacing.lg),
        children: [
          Text(l10n.languageSectionTitle, style: theme.textTheme.titleMedium),
          const SizedBox(height: AppSpacing.md),
          const LanguageSelector(),
          const SizedBox(height: AppSpacing.xl),
          const Divider(),
          ListTile(
            contentPadding: EdgeInsets.zero,
            leading: const Icon(Icons.text_fields_outlined),
            title: Text(l10n.glyphProbeTitle),
            trailing: const Icon(Icons.chevron_right),
            onTap: () => context.push(AppRoutes.glyphProbe),
          ),
          const Divider(),
          const SizedBox(height: AppSpacing.lg),
          const _ServerConfigLine(),
        ],
      ),
    );
  }
}

/// Строка о лиге и сезоне из `/config/`.
///
/// Единственное место недели 3, где виден ответ бэкенда: пока экраны данных не
/// написаны, эта строка показывает, что клиент ходит в API и что старт им не
/// гейтится — интерфейс уже нарисован, а строка появляется, когда придёт ответ.
class _ServerConfigLine extends ConsumerWidget {
  const _ServerConfigLine();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final theme = Theme.of(context);
    final config = ref.watch(configProvider);

    // Ни спиннера, ни сообщения об ошибке: строка служебная, и до ответа
    // (как и при недоступном бэкенде) экран должен выглядеть законченным.
    return config.maybeWhen(
      data: (data) {
        // `name` бэкенд отдаёт уже на языке запроса (`apps/models_base.py:89`),
        // поэтому строка заодно показывает, что `Accept-Language` доехал:
        // после переключения языка название лиги меняется вместе с интерфейсом.
        final title = data.value.tournament?.name;
        final season = data.value.currentSeason;
        if (title == null || season == null) return const SizedBox.shrink();
        return Text(
          AppL10n.of(context).leagueSeasonSummary(title, season),
          style: theme.textTheme.bodySmall,
        );
      },
      orElse: () => const SizedBox.shrink(),
    );
  }
}
