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

  /// Отступы и выравнивание — забота места, где кнопка стоит.
  ///
  /// Раньше они жили здесь и были раскладкой первого экрана, куда кнопку
  /// поставили (факты матча). На экране блокировки устаревшей версии это
  /// вылезло: единственное действие экрана, который нельзя закрыть, оказалось
  /// прижато к левому краю, тогда как все прочие действия `StatusView` идут во
  /// всю ширину (найдено `ds-parity` этапа 9).
  @override
  Widget build(BuildContext context) => OutlinedButton.icon(
        onPressed: () => _open(context),
        icon: Icon(icon, size: AppSpacing.lg),
        label: Text(label),
      );

  Future<void> _open(BuildContext context) async {
    // Всё, что зависит от контекста, читается до `await`: за время открытия
    // экран может уйти, и обращение к его контексту после этого — исключение.
    final messenger = ScaffoldMessenger.of(context);
    final failureText = AppL10n.of(context).externalLinkFailed;

    // Схема проверяется здесь, хотя бэкенд уже фильтрует её при загрузке
    // (`apps/ingest/mappers.safe_url`): адрес приходит из внешнего источника,
    // и клиент не обязан полагаться на то, что каждый будущий путь записи в
    // базу пройдёт через тот же фильтр. Открывать `tel:`, `file:` или
    // `javascript:` из кнопки «Билеты» приложение не должно ни при каких
    // данных.
    final uri = Uri.tryParse(url);
    final isWebAddress =
        uri != null && (uri.isScheme('https') || uri.isScheme('http'));
    final opened = isWebAddress &&
        await launchUrl(uri, mode: LaunchMode.externalApplication);
    if (opened) return;

    messenger.showSnackBar(SnackBar(content: Text(failureText)));
  }
}
