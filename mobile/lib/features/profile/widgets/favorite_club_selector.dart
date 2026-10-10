import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/profile/profile_providers.dart';
import 'package:qfl/features/profile/widgets/club_sheet.dart';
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
/// настройка, и без аккаунта его хранить негде (в отличие от языка). Гостю
/// клуб выбирается на экране настроек пушей — там он живёт в самом устройстве
/// (`Device.favorite_team`) и нужен ровно для голов любимого клуба.
class FavoriteClubSelector extends ConsumerWidget {
  /// Создаёт строку выбора любимого клуба.
  const FavoriteClubSelector({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(meProvider).value;
    final teams = ref.watch(teamsProvider).value?.value ?? const <Team>[];
    if (me == null) return const SizedBox.shrink();

    return ClubRow(
      club: teams.where((team) => team.id == me.favoriteTeam).firstOrNull,
      // Список клубов может быть ещё не загружен (офлайн, первый запуск):
      // тогда выбирать не из чего, и строка не открывается — вместо пустого
      // листа, в котором человек ждал бы появления клубов.
      onTap: teams.isEmpty
          ? null
          : () => _choose(context, ref, teams, me.favoriteTeam),
    );
  }

  Future<void> _choose(
    BuildContext context,
    WidgetRef ref,
    List<Team> teams,
    int? current,
  ) async {
    final messenger = ScaffoldMessenger.of(context);
    final l10n = AppL10n.of(context);
    final chosen = await chooseClub(context, teams, selected: current);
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
