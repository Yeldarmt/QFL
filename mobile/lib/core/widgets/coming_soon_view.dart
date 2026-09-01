import 'package:flutter/material.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Экран раздела, который появится позже.
///
/// Роут при этом настоящий и адресуемый: заглушка меняется на экран, а
/// навигация, диплинки и восстановление состояния уже работают.
class ComingSoonView extends StatelessWidget {
  /// Создаёт заглушку раздела.
  const ComingSoonView({required this.icon, super.key});

  /// Иконка раздела: у таба — та же, что в нижней навигации, у экрана вне
  /// табов — та, по которой на него приходят.
  final IconData icon;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return StatusView(
      icon: icon,
      title: l10n.comingSoonTitle,
      body: l10n.comingSoonBody,
    );
  }
}
