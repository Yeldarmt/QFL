import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Экран без содержимого: заглушка раздела, пустой список, ошибка загрузки.
///
/// Один виджет на все такие состояния — иначе «нет данных», «нет сети» и
/// «раздел в разработке» разъезжаются по вёрстке, хотя пользователь видит их
/// в одном и том же месте экрана.
class StatusView extends StatelessWidget {
  /// Создаёт состояние без содержимого.
  const StatusView({
    required this.icon,
    required this.title,
    this.body,
    this.action,
    super.key,
  });

  /// Иконка состояния.
  final IconData icon;

  /// Заголовок: что произошло.
  final String title;

  /// Пояснение под заголовком.
  final String? body;

  /// Действие — например, кнопка повтора.
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final body = this.body;
    final action = this.action;

    return Center(
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              icon,
              size: AppSizes.emptyStateIcon,
              color: theme.colorScheme.onSurfaceVariant,
            ),
            const SizedBox(height: AppSpacing.lg),
            Text(title, style: theme.textTheme.titleMedium),
            if (body != null) ...[
              const SizedBox(height: AppSpacing.sm),
              Text(
                body,
                textAlign: TextAlign.center,
                style: theme.textTheme.bodySmall,
              ),
            ],
            if (action != null) ...[
              const SizedBox(height: AppSpacing.lg),
              action,
            ],
          ],
        ),
      ),
    );
  }
}
