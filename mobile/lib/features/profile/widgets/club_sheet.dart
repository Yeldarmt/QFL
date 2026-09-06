import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Выбранный в листе клуб; `null` в [teamId] — «снять выбор».
///
/// Обёртка вокруг идентификатора нужна, чтобы отличить «закрыл лист, ничего не
/// выбрав» (`null` из `showModalBottomSheet`) от «выбрал „без клуба“».
class ClubChoice {
  /// Создаёт результат выбора.
  const ClubChoice(this.teamId);

  /// Идентификатор клуба; `null` — клуб снят.
  final int? teamId;
}

/// Показывает лист выбора клуба. `null` — лист закрыли, ничего не выбрав.
Future<ClubChoice?> chooseClub(BuildContext context, List<Team> teams) =>
    showModalBottomSheet<ClubChoice>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (context) => _ClubSheet(teams: teams),
    );

/// Строка «любимый клуб»: монограмма клуба, его имя и переход в лист выбора.
///
/// Один виджет на два места, потому что мест ровно два и они разные по адресу
/// записи: в профиле клуб уезжает в `/me/` (`FavoriteClubSelector`), а на
/// экране настроек пушей у гостя — в `Device.favorite_team`, потому что
/// профиля у него нет вовсе (§4.5). Показывается при этом одно и то же, и две
/// копии этой строки разошлись бы на первой же правке.
class ClubRow extends StatelessWidget {
  /// Создаёт строку выбора клуба.
  const ClubRow({required this.club, required this.onTap, super.key});

  /// Выбранный клуб; `null` — выбора ещё не было.
  final Team? club;

  /// Открыть лист выбора. `null` — список клубов ещё не загружен.
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: club == null
          ? const Icon(Icons.shield_outlined)
          : ClubLogo(
              name: club!.name,
              logoUrl: club!.logoUrl,
              colorHex: club!.primaryColor,
              size: AppSizes.clubLogoRow,
            ),
      title: Text(club?.name ?? l10n.profileFavoriteClubEmpty),
      subtitle: Text(l10n.profileFavoriteClubTitle),
      trailing: const Icon(Icons.chevron_right),
      onTap: onTap,
    );
  }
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
                    onTap: () => Navigator.of(context).pop(ClubChoice(team.id)),
                  ),
                const Divider(),
                ListTile(
                  leading: const Icon(Icons.block_outlined),
                  title: Text(l10n.profileFavoriteClubClear),
                  onTap: () =>
                      Navigator.of(context).pop(const ClubChoice(null)),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
