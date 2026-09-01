import 'package:flutter/material.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/widgets/coming_soon_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Приватные лиги фэнтези; экран появится на неделе 6.
class LeaguesScreen extends StatelessWidget {
  /// Создаёт экран лиг.
  const LeaguesScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).navLeagues)),
        body: const AccountGuard(
          child: ComingSoonView(icon: Icons.groups_outlined),
        ),
      );
}
