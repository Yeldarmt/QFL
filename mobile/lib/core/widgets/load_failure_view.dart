import 'package:flutter/material.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Ошибка загрузки, когда показать нечего.
///
/// Кеш сюда не попадает: пока он есть, §3.4 требует показать его с плашкой
/// возраста, а не экран ошибки. Разделение «нет сети» и «сервер ответил
/// ошибкой» пользователю не косметика: в первом случае помогает он сам, во
/// втором — только ожидание.
class LoadFailureView extends StatelessWidget {
  /// Создаёт состояние неудачной загрузки.
  const LoadFailureView({
    required this.error,
    required this.onRetry,
    super.key,
  });

  /// Ошибка, с которой упала загрузка.
  final Object error;

  /// Повторить запрос.
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final isOffline = error is ApiUnavailable || error is ApiTimeout;

    return StatusView(
      icon: isOffline ? Icons.wifi_off_outlined : Icons.error_outline,
      title: isOffline ? l10n.offlineTitle : l10n.loadErrorTitle,
      body: isOffline ? l10n.offlineBody : l10n.loadErrorBody,
      action: FilledButton(onPressed: onRetry, child: Text(l10n.retry)),
    );
  }
}
