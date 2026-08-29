import 'package:flutter/material.dart';
import 'package:qfl/core/widgets/coming_soon_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Матчи: список туров и карточки матчей — этап 4.
class MatchesScreen extends StatelessWidget {
  /// Создаёт экран матчей.
  const MatchesScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).navMatches)),
        body: const ComingSoonView(icon: Icons.sports_soccer_outlined),
      );
}
