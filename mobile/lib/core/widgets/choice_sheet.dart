import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';

/// Выбранное в листе значение.
///
/// Обёртка нужна, чтобы отличить «закрыл лист, ничего не выбрав» (`null` из
/// `showModalBottomSheet`) от «выбрал пункт со значением `null`» — «все клубы»,
/// «без клуба».
class SheetChoice<T> {
  /// Создаёт результат выбора.
  const SheetChoice(this.value);

  /// Значение выбранного пункта.
  final T value;
}

/// Пункт листа выбора.
class ChoiceOption<T> {
  /// Создаёт пункт.
  const ChoiceOption({required this.value, required this.label, this.leading});

  /// Значение, которое вернёт пункт.
  final T value;

  /// Подпись пункта.
  final String label;

  /// Знак слева: логотип клуба, иконка.
  final Widget? leading;
}

/// Пункт клуба с логотипом — один на лист любимого клуба и фильтр клуба, чтобы
/// пункты двух листов не разошлись на первой же правке вида.
ChoiceOption<int?> clubChoiceOption(Team team) => ChoiceOption(
  value: team.id,
  label: team.name,
  leading: ClubLogo(
    name: team.name,
    logoUrl: team.logoUrl,
    colorHex: team.primaryColor,
    size: AppSizes.clubLogoRow,
  ),
);

/// Показывает лист выбора из списка. `null` — лист закрыли, ничего не выбрав.
///
/// Один лист на все длинные списки приложения — клубы профиля и фильтров,
/// порядок сортировки: полноэкранный лист прокручивается и на 360×640 при
/// крупном шрифте, а выпадающее меню на таких размерах обрезало хвост списка
/// (находка сухого прогона 2). [selected] — отметка текущего пункта, `null` —
/// отмечать нечего. [footer] — пункты под разделителем: «Без клуба».
Future<SheetChoice<T>?> showChoiceSheet<T>(
  BuildContext context, {
  required String title,
  required List<ChoiceOption<T>> options,
  SheetChoice<T>? selected,
  List<ChoiceOption<T>> footer = const [],
}) => showModalBottomSheet<SheetChoice<T>>(
  context: context,
  useSafeArea: true,
  isScrollControlled: true,
  builder: (context) => _ChoiceSheet<T>(
    title: title,
    options: options,
    selected: selected,
    footer: footer,
  ),
);

class _ChoiceSheet<T> extends StatelessWidget {
  const _ChoiceSheet({
    required this.title,
    required this.options,
    required this.selected,
    required this.footer,
  });

  final String title;
  final List<ChoiceOption<T>> options;
  final SheetChoice<T>? selected;
  final List<ChoiceOption<T>> footer;

  Widget _tile(BuildContext context, ChoiceOption<T> option) {
    final isSelected = selected != null && selected!.value == option.value;
    return ListTile(
      leading: option.leading,
      title: Text(option.label),
      selected: isSelected,
      trailing: isSelected ? const Icon(Icons.check) : null,
      onTap: () => Navigator.of(context).pop(SheetChoice<T>(option.value)),
    );
  }

  @override
  Widget build(BuildContext context) => SafeArea(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Semantics(
            header: true,
            child: Text(title, style: Theme.of(context).textTheme.titleMedium),
          ),
        ),
        Flexible(
          child: ListView(
            shrinkWrap: true,
            children: [
              for (final option in options) _tile(context, option),
              if (footer.isNotEmpty) ...[
                const Divider(),
                for (final option in footer) _tile(context, option),
              ],
            ],
          ),
        ),
      ],
    ),
  );
}
