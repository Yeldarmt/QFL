import 'package:flutter/material.dart';
import 'package:qfl/core/widgets/coming_soon_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Фэнтези — ядро продукта; экран собирается на неделе 6.
class FantasyScreen extends StatelessWidget {
  /// Создаёт экран фэнтези.
  const FantasyScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).navFantasy)),
        body: const ComingSoonView(icon: Icons.shield_outlined),
      );
}
