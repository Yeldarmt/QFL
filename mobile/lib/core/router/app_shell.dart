import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/navigation/unsaved_changes.dart';
import 'package:qfl/features/onboarding/language_prompt.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Оболочка с нижней навигацией (§8).
///
/// Каждый таб держит собственный стек: возврат с экрана клуба в «Матчи» не
/// должен ронять историю соседнего таба.
///
/// Она же спрашивает подтверждение перед уходом с экрана, где осталась
/// несохранённая правка (`unsavedChangesProvider`). Спрашивает именно
/// оболочка, потому что смену таба выполняет она: экран о ней узнаёт уже
/// постфактум, когда спрашивать поздно. Про содержание правки оболочка при
/// этом ничего не знает — только про флаг.
class AppShell extends ConsumerWidget {
  /// Создаёт оболочку вокруг активного таба.
  const AppShell({required this.navigationShell, super.key});

  /// Состояние табов от `go_router`.
  final StatefulNavigationShell navigationShell;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);

    return Scaffold(
      // Предложение сменить язык живёт здесь, а не в `MaterialApp.builder`:
      // builder стоит ВЫШЕ `Navigator`, и модальный лист из него не
      // открывается — `showModalBottomSheet` не находит навигатор в контексте.
      body: LanguagePromptHost(child: navigationShell),
      bottomNavigationBar: NavigationBar(
        selectedIndex: navigationShell.currentIndex,
        onDestinationSelected: (index) => _select(context, ref, index),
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

  /// Переключает таб, спросив про несохранённое.
  ///
  /// `initialLocation: true` на повторном тапе возвращает таб в корень —
  /// привычное поведение нижней навигации.
  Future<void> _select(BuildContext context, WidgetRef ref, int index) async {
    final isSameTab = index == navigationShell.currentIndex;
    if (!isSameTab && ref.read(unsavedChangesProvider)) {
      if (!await _confirmLeaving(context)) return;
      ref.read(unsavedChangesProvider.notifier).discard();
    }
    navigationShell.goBranch(index, initialLocation: isSameTab);
  }

  /// Спрашивает, уходить ли, потеряв правку.
  Future<bool> _confirmLeaving(BuildContext context) async {
    final l10n = AppL10n.of(context);
    final leave = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(l10n.unsavedChangesTitle),
        content: Text(l10n.unsavedChangesBody),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: Text(l10n.unsavedChangesStay),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(l10n.unsavedChangesLeave),
          ),
        ],
      ),
    );
    return leave ?? false;
  }
}
