import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/choice_sheet.dart';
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
///
/// Лист общий (`showChoiceSheet`): тот же рисует фильтры клуба и порядка в
/// фэнтези. Здесь — только клубы с логотипами и «Без клуба» под чертой.
Future<ClubChoice?> chooseClub(
  BuildContext context,
  List<Team> teams, {
  required int? selected,
}) async {
  final l10n = AppL10n.of(context);
  final chosen = await showChoiceSheet<int?>(
    context,
    title: l10n.profileFavoriteClubTitle,
    // Отметка — только у выбранного клуба: «Без клуба» при пустом выборе не
    // отмечается, пустой профиль — не осознанный отказ от клуба.
    selected: selected == null ? null : SheetChoice(selected),
    options: [for (final team in teams) clubChoiceOption(team)],
    footer: [
      ChoiceOption(
        value: null,
        label: l10n.profileFavoriteClubClear,
        leading: const Icon(Icons.block_outlined),
      ),
    ],
  );
  return chosen == null ? null : ClubChoice(chosen.value);
}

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
