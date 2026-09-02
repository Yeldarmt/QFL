import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/profile/profile_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Любимый клуб (§4.5) — и единственный способ получить клубную лигу (§4.4).
///
/// Заведён на этапе 7 недели 6, хотя поле в контракте с недели 5: клубная лига
/// заводится не действием, а полем `user.favorite_team`, и выставить его в
/// приложении было негде — то есть треть §4.4 была недостижима для живого
/// пользователя, а объяснение «клубной лиги нет, потому что клуб не выбран»
/// упиралось в тупик.
///
/// Гостю не показывается: клуб — часть профиля на сервере, а не локальная
/// настройка, и без аккаунта его хранить негде (в отличие от языка).
class FavoriteClubSelector extends ConsumerWidget {
  /// Создаёт строку выбора любимого клуба.
  const FavoriteClubSelector({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final me = ref.watch(meProvider).value;
    final teams = ref.watch(teamsProvider).value?.value ?? const <Team>[];
    if (me == null) return const SizedBox.shrink();

    final club = teams.where((team) => team.id == me.favoriteTeam).firstOrNull;

    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: club == null
          ? const Icon(Icons.shield_outlined)
          : ClubLogo(
              name: club.name,
              logoUrl: club.logoUrl,
              colorHex: club.primaryColor,
              size: AppSizes.clubLogoRow,
            ),
      title: Text(club?.name ?? l10n.profileFavoriteClubEmpty),
      subtitle: Text(l10n.profileFavoriteClubTitle),
      trailing: const Icon(Icons.chevron_right),
      // Список клубов может быть ещё не загружен (офлайн, первый запуск):
      // тогда выбирать не из чего, и строка не открывается — вместо пустого
      // листа, в котором человек ждал бы появления клубов.
      onTap: teams.isEmpty ? null : () => _choose(context, ref, teams),
    );
  }

  Future<void> _choose(
    BuildContext context,
    WidgetRef ref,
    List<Team> teams,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    final l10n = AppL10n.of(context);
    final chosen = await showModalBottomSheet<_Choice>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (context) => _ClubSheet(teams: teams),
    );
    if (chosen == null) return;

    try {
      await ref.read(meProvider.notifier).setFavoriteClub(chosen.teamId);
    } on ApiException catch (error) {
      // Отказ показывается снеком, а не подменой профиля: экран остаётся
      // читаемым, а повторить выбор можно тем же тапом.
      messenger.showSnackBar(
        SnackBar(
          content: Text(
            apiErrorLabel(
              error,
              l10n,
              fallback: l10n.profileFavoriteClubFailed,
            ),
          ),
        ),
      );
    }
  }
}

/// Выбранный в листе клуб; `null` в [teamId] — «снять выбор».
///
/// Обёртка вокруг идентификатора нужна, чтобы отличить «закрыл лист, ничего не
/// выбрав» (`null` из `showModalBottomSheet`) от «выбрал „без клуба“».
class _Choice {
  const _Choice(this.teamId);

  final int? teamId;
}

class _ClubSheet extends StatelessWidget {
  const _ClubSheet({required this.teams});

  final List<Team> teams;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return SafeArea(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Padding(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: Semantics(
              header: true,
              child: Text(
                l10n.profileFavoriteClubTitle,
                style: theme.textTheme.titleMedium,
              ),
            ),
          ),
          Flexible(
            child: ListView(
              shrinkWrap: true,
              children: [
                for (final team in teams)
                  ListTile(
                    leading: ClubLogo(
                      name: team.name,
                      logoUrl: team.logoUrl,
                      colorHex: team.primaryColor,
                      size: AppSizes.clubLogoRow,
                    ),
                    title: Text(team.name),
                    onTap: () => Navigator.of(context).pop(_Choice(team.id)),
                  ),
                const Divider(),
                ListTile(
                  leading: const Icon(Icons.block_outlined),
                  title: Text(l10n.profileFavoriteClubClear),
                  onTap: () => Navigator.of(context).pop(const _Choice(null)),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
