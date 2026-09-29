import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/l10n/app_l10n.dart';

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

    return MenuAnchor(
      menuChildren: [
        MenuItemButton(
          onPressed: () => onChanged(null),
          child: Text(l10n.fantasyFilterClubAll),
        ),
        for (final team in clubs)
          MenuItemButton(
            onPressed: () => onChanged(team.id),
            child: Text(team.name),
          ),
      ],
      builder: (context, controller, child) => FilterChip(
        label: Text(club?.name ?? l10n.fantasyFilterClubAll),
        selected: selected != null,
        avatar: const Icon(Icons.expand_more),
        onSelected: (_) =>
            controller.isOpen ? controller.close() : controller.open(),
      ),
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

    return MenuAnchor(
      menuChildren: [
        for (final option in _offered)
          MenuItemButton(
            onPressed: () => onChanged(option),
            child: Text(label(option)),
          ),
      ],
      // Порядок задан всегда, поэтому «выбрано» здесь не про фильтрацию:
      // подсвечивать нечего, чип только открывает меню.
      builder: (context, controller, child) => FilterChip(
        label: Text(label(sort)),
        avatar: const Icon(Icons.swap_vert),
        onSelected: (_) =>
            controller.isOpen ? controller.close() : controller.open(),
      ),
    );
  }
}
