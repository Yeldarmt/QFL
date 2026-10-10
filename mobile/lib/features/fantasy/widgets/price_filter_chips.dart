import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/choice_sheet.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Открывает лист выбора клуба фильтра: «все клубы» и клубы справочника.
///
/// `null` — лист закрыли; [SheetChoice.value] `null` — «все клубы». Лист один
/// на чип клуба и на строку «Клуб» в листе фильтров прайс-листа.
Future<SheetChoice<int?>?> chooseFilterClub(
  BuildContext context, {
  required List<Team> clubs,
  required int? selected,
}) {
  final l10n = AppL10n.of(context);
  return showChoiceSheet<int?>(
    context,
    title: l10n.fantasyFilterClubTitle,
    selected: SheetChoice(selected),
    options: [
      ChoiceOption(value: null, label: l10n.fantasyFilterClubAll),
      for (final team in clubs) clubChoiceOption(team),
    ],
  );
}

/// Строка клуба в листе фильтров: короткий набор (позиция) там чипами,
/// длинный (клуб) — строкой того же вида, что «любимый клуб» в профиле
/// (`ClubRow`: логотип, имя, подпись «Клуб» под ним), и открывает тот же лист
/// списка, что и чип клуба.
class ClubFilterRow extends StatelessWidget {
  /// Создаёт строку выбора клуба.
  const ClubFilterRow({
    required this.clubs,
    required this.selected,
    required this.onChanged,
    super.key,
  });

  /// Клубы справочника, из которых выбирают.
  final List<Team> clubs;

  /// Выбранный клуб; `null` — все клубы.
  final int? selected;

  /// Действие по выбору клуба; `null` в аргументе — «все клубы».
  final ValueChanged<int?> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final club = clubs.where((team) => team.id == selected).firstOrNull;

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
      title: Text(club?.name ?? l10n.fantasyFilterClubAll),
      subtitle: Text(l10n.fantasyFilterClubTitle),
      trailing: const Icon(Icons.chevron_right),
      onTap: () async {
        final chosen = await chooseFilterClub(
          context,
          clubs: clubs,
          selected: selected,
        );
        if (chosen != null) onChanged(chosen.value);
      },
    );
  }
}

/// Выбор клуба прайс-листа: все или один.
///
/// Публичный: чипом пользуются и лист выбора игрока
/// (`player_picker_sheet.dart`), и полноэкранный прайс-лист (неделя 12b) —
/// второй разбор списка клубов разошёлся бы с первым на первом же новом
/// клубе сезона.
class ClubFilterChip extends StatelessWidget {
  /// Создаёт чип выбора клуба.
  const ClubFilterChip({
    required this.clubs,
    required this.selected,
    required this.onChanged,
    super.key,
  });

  /// Клубы справочника, из которых выбирают.
  final List<Team> clubs;

  /// Выбранный клуб; `null` — все клубы.
  final int? selected;

  /// Действие по выбору клуба; `null` в аргументе — «все клубы».
  final ValueChanged<int?> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final club = clubs.where((team) => team.id == selected).firstOrNull;

    return FilterChip(
      label: Text(club?.name ?? l10n.fantasyFilterClubAll),
      selected: selected != null,
      avatar: const Icon(Icons.expand_more),
      onSelected: (_) async {
        final chosen = await chooseFilterClub(
          context,
          clubs: clubs,
          selected: selected,
        );
        if (chosen != null) onChanged(chosen.value);
      },
    );
  }
}

/// Выбор порядка прайс-листа: по цене в обе стороны, по показателям или по
/// фамилии.
///
/// Публичный по той же причине, что и [ClubFilterChip]: порядок прайс-листа
/// один контракт (`Sort`) на лист выбора игрока и полноэкранный прайс-лист.
class SortFilterChip extends StatelessWidget {
  /// Создаёт чип выбора порядка.
  const SortFilterChip({
    required this.sort,
    required this.onChanged,
    super.key,
  });

  /// Порядки, которые предлагает чип.
  ///
  /// Все, что знает контракт: каждое поле, по которому здесь сортируют, в
  /// строке видно — иначе список перестраивался бы без видимой пользователю
  /// причины. Порядок пунктов меню — парами «больше сверху / меньше сверху»,
  /// от денег к игре: цену человек держит в голове всегда, остальным
  /// пользуется, когда выбирает между двумя по карману.
  static const List<Sort> _offered = [
    Sort.minusPrice,
    Sort.price,
    Sort.minusPoints,
    Sort.points,
    Sort.minusForm,
    Sort.form,
    Sort.minusOwnership,
    Sort.ownership,
    Sort.name,
  ];

  /// Текущий порядок.
  final Sort sort;

  /// Действие по выбору порядка.
  final ValueChanged<Sort> onChanged;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    String label(Sort sort) => switch (sort) {
      Sort.minusPrice => l10n.fantasySortPriceDesc,
      Sort.price => l10n.fantasySortPriceAsc,
      Sort.minusPoints => l10n.fantasySortPointsDesc,
      Sort.points => l10n.fantasySortPointsAsc,
      Sort.minusForm => l10n.fantasySortFormDesc,
      Sort.form => l10n.fantasySortFormAsc,
      Sort.minusOwnership => l10n.fantasySortOwnershipDesc,
      Sort.ownership => l10n.fantasySortOwnershipAsc,
      Sort.name => l10n.fantasySortName,
      Sort.$unknown => l10n.unknownCode,
    };

    // Порядок задан всегда, поэтому «выбрано» здесь не про фильтрацию:
    // подсвечивать нечего, чип только открывает лист.
    return FilterChip(
      label: Text(label(sort)),
      avatar: const Icon(Icons.swap_vert),
      onSelected: (_) async {
        final chosen = await showChoiceSheet<Sort>(
          context,
          title: l10n.fantasySortTitle,
          selected: SheetChoice(sort),
          options: [
            for (final option in _offered)
              ChoiceOption(value: option, label: label(option)),
          ],
        );
        if (chosen != null) onChanged(chosen.value);
      },
    );
  }
}
