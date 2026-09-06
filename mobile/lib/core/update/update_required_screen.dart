import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/update/update_providers.dart';
import 'package:qfl/core/widgets/external_link_button.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Экран устаревшей версии: приложение дальше не работает, пока не обновят.
///
/// Экран, а не диалог, — так требует §7: диалог закрывается, и закрывший его
/// человек остаётся в версии, которую бэкенд уже не поддерживает. Здесь
/// закрывать нечего: экран подменяет собой всё дерево, а системная кнопка
/// «назад» гасится `PopScope`.
///
/// Кнопки может не быть вовсе, и это не недоделка: адрес стора приезжает из
/// `/config/`, приложение не опубликовано (§10), и кнопка, уводящая на
/// несуществующую страницу стора, обещала бы выход, которого нет (решение 1
/// kickoff этапа 9). Появится адрес — появится и кнопка, без релиза клиента.
class UpdateRequiredScreen extends ConsumerWidget {
  /// Создаёт экран устаревшей версии.
  const UpdateRequiredScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final storeUrl = ref.watch(storeUrlProvider);

    return PopScope(
      canPop: false,
      child: Scaffold(
        body: SafeArea(
          child: StatusView(
            icon: Icons.system_update,
            title: l10n.updateRequiredTitle,
            body: l10n.updateRequiredBody,
            // Во всю ширину, как всякое действие `StatusView`: это
            // единственное, что человек может сделать на экране, который
            // нельзя закрыть.
            action: storeUrl.isEmpty
                ? null
                : SizedBox(
                    width: double.infinity,
                    child: ExternalLinkButton(
                      label: l10n.updateRequiredAction,
                      url: storeUrl,
                      icon: Icons.open_in_new,
                    ),
                  ),
          ),
        ),
      ),
    );
  }
}
