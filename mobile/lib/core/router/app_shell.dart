import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/features/onboarding/language_prompt.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Оболочка с нижней навигацией (§8).
///
/// Каждый таб держит собственный стек: возврат с экрана клуба в «Матчи» не
/// должен ронять историю соседнего таба.
class AppShell extends StatelessWidget {
  /// Создаёт оболочку вокруг активного таба.
  const AppShell({required this.navigationShell, super.key});

  /// Состояние табов от `go_router`.
  final StatefulNavigationShell navigationShell;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Scaffold(
      // Предложение сменить язык живёт здесь, а не в `MaterialApp.builder`:
      // builder стоит ВЫШЕ `Navigator`, и модальный лист из него не
      // открывается — `showModalBottomSheet` не находит навигатор в контексте.
      body: LanguagePromptHost(child: navigationShell),
      bottomNavigationBar: NavigationBar(
        selectedIndex: navigationShell.currentIndex,
        // `initialLocation: true` на повторном тапе возвращает таб в корень —
        // привычное поведение нижней навигации.
        onDestinationSelected: (index) => navigationShell.goBranch(
          index,
          initialLocation: index == navigationShell.currentIndex,
        ),
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.shield_outlined),
            selectedIcon: const Icon(Icons.shield),
            label: l10n.navFantasy,
          ),
          NavigationDestination(
            icon: const Icon(Icons.sports_soccer_outlined),
            selectedIcon: const Icon(Icons.sports_soccer),
            label: l10n.navMatches,
          ),
          NavigationDestination(
            icon: const Icon(Icons.leaderboard_outlined),
            selectedIcon: const Icon(Icons.leaderboard),
            label: l10n.navStandings,
          ),
          NavigationDestination(
            icon: const Icon(Icons.groups_outlined),
            selectedIcon: const Icon(Icons.groups),
            label: l10n.navLeagues,
          ),
          NavigationDestination(
            icon: const Icon(Icons.person_outline),
            selectedIcon: const Icon(Icons.person),
            label: l10n.navProfile,
          ),
        ],
      ),
    );
  }
}
