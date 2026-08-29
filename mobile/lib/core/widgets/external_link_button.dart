import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';
import 'package:url_launcher/url_launcher.dart';

/// Кнопка, уводящая на внешний адрес: билеты, протокол матча.
///
/// Открывает адрес во внешнем приложении, а не внутри своего окна: сайт лиги
/// и площадка билетов — чужие страницы, и показывать их в рамке приложения
/// значило бы выдавать их за свои.
///
/// Открыть удаётся не всегда — битый адрес, отсутствие браузера, запрет
/// системы, — и тогда пользователь получает сообщение, а не тап в пустоту.
class ExternalLinkButton extends StatelessWidget {
  /// Создаёт кнопку внешней ссылки.
  const ExternalLinkButton({
    required this.label,
    required this.url,
    required this.icon,
    super.key,
  });

  /// Подпись кнопки — из ARB.
  final String label;

  /// Адрес, который откроется вне приложения.
  final String url;

  /// Значок рядом с подписью.
  final IconData icon;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.xs,
        ),
        child: Align(
          alignment: AlignmentDirectional.centerStart,
          child: OutlinedButton.icon(
            onPressed: () => _open(context),
            icon: Icon(icon, size: AppSpacing.lg),
            label: Text(label),
          ),
        ),
      );

  Future<void> _open(BuildContext context) async {
    // Всё, что зависит от контекста, читается до `await`: за время открытия
    // экран может уйти, и обращение к его контексту после этого — исключение.
    final messenger = ScaffoldMessenger.of(context);
    final failureText = AppL10n.of(context).externalLinkFailed;

    final uri = Uri.tryParse(url);
    final opened = uri != null &&
        await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (opened) return;

    messenger.showSnackBar(SnackBar(content: Text(failureText)));
  }
}
