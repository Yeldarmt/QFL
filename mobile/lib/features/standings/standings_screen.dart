import 'package:flutter/material.dart';
import 'package:qfl/core/widgets/coming_soon_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Турнирная таблица — этап 5.
class StandingsScreen extends StatelessWidget {
  /// Создаёт экран таблицы.
  const StandingsScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).navStandings)),
        body: const ComingSoonView(icon: Icons.leaderboard_outlined),
      );
}
