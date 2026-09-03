import 'package:flutter/material.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Ошибка загрузки, когда показать нечего.
///
/// Кеш сюда не попадает: пока он есть, §3.4 требует показать его с плашкой
/// возраста, а не экран ошибки. Разделение «нет сети» и «сервер ответил
/// ошибкой» пользователю не косметика: в первом случае помогает он сам, во
/// втором — только ожидание.
///
/// Третий случай — отказ по правилу ([ApiDomainError]) с ИЗВЕСТНЫМ нам кодом:
/// бэкенд назвал причину, и подпись к ней есть в ARB. Такой отказ не «ошибка
/// загрузки», а ответ по существу — «серия ещё не началась», «чужой состав
/// откроется после дедлайна», — поэтому он показывается своим текстом и без
/// кнопки повтора: повторять нечего, ответ не изменится.
///
/// Из третьего случая есть одно исключение — ограничение частоты
/// (`ApiDomainErrorLabel.waitHelps`): причина названа, но снимается она
/// временем, и повтор после ожидания — единственное, что человеку остаётся.
///
/// Незнакомый код сюда НЕ относится, хотя приезжает в том же конверте:
/// глобальный обработчик бэкенда оборачивает любой отказ, и по одному наличию
/// конверта экран остался бы без выхода — с текстом «попробуйте ещё раз» и без
/// возможности попробовать.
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
    final error = this.error;

    // Отказ по правилу проверяется первым: он конкретнее прочих, и общая
    // подпись «не удалось загрузить» поверх него была бы прямой потерей
    // причины, которую бэкенд назвал.
    //
    // Но только ПОНЯТЫЙ отказ: `knownLabel`, а не `label`. Глобальный
    // обработчик бэкенда заворачивает в конверт `{code}` любой отказ, включая
    // обычные 404 и 403 справочной части, и по одному наличию конверта экран
    // отнимал кнопку повтора у чего угодно — показывая при этом «Попробуйте
    // ещё раз». Незнакомый код падает ниже, в общую ветку с кнопкой.
    if (error is ApiDomainError) {
      final known = error.knownLabel(l10n);
      // Ограничение частоты — единственный понятый отказ, который проходит
      // сам: кнопку у него не отнимаем, а рядом говорим, сколько ждать, если
      // сервер это назвал. Без кнопки экран в день тура оставался без выхода
      // (докстрока `waitHelps`).
      if (known != null && error.waitHelps) {
        return StatusView(
          icon: Icons.timer_outlined,
          title: known,
          body: error.retryDelayLabel(l10n),
          action: FilledButton(onPressed: onRetry, child: Text(l10n.retry)),
        );
      }
      if (known != null) {
        return StatusView(icon: Icons.info_outline, title: known);
      }
    }

    final isOffline = error is ApiUnavailable || error is ApiTimeout;

    return StatusView(
      icon: isOffline ? Icons.wifi_off_outlined : Icons.error_outline,
      title: isOffline ? l10n.offlineTitle : l10n.loadErrorTitle,
      body: isOffline ? l10n.offlineBody : l10n.loadErrorBody,
      action: FilledButton(onPressed: onRetry, child: Text(l10n.retry)),
    );
  }
}
