import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';

/// Алфавитный список клубов (§2.3).
///
/// Порядок приходит с бэкенда и здесь не меняется: сортировка идёт коллацией
/// языка запроса (`catalog/0003`), а `String.compareTo` в Dart сравнивает
/// кодовые точки — казахская К перед Қ так не получится.
class TeamList extends StatelessWidget {
  /// Создаёт список клубов.
  const TeamList({required this.teams, super.key});

  /// Клубы в порядке, заданном бэкендом.
  final List<Team> teams;

  @override
  Widget build(BuildContext context) => ListView.builder(
    // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
    // `RefreshIndicator` не срабатывает, когда содержимое короче
    // экрана и прокручивать нечего.
    physics: const AlwaysScrollableScrollPhysics(),
        itemCount: teams.length,
        itemBuilder: (context, index) {
          final team = teams[index];
          return ListTile(
            leading: ClubLogo(
              name: team.name,
              logoUrl: team.logoUrl,
              colorHex: team.primaryColor,
            ),
            title: Text(team.name),
            subtitle: team.city.isEmpty ? null : Text(team.city),
            contentPadding: const EdgeInsets.symmetric(
              horizontal: AppSpacing.lg,
              vertical: AppSpacing.xs,
            ),
            onTap: () => context.push(AppRoutes.team(team.id)),
          );
        },
      );
}
