import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';

/// Высота ленты.
///
/// Сорок восемь — минимальная область нажатия по Material: чип ниже неё
/// промахивается пальцем. Не `AppSizes.buttonHeight`, хотя число там то же:
/// совпадение случайное, и связав их, мы бы двигали ленту вслед за кнопкой
/// (разобрано на ревью недели 6, `QFL-W6/checks/final-ds-parity.md`).
const _stripHeight = 48.0;

/// Одна позиция ленты: что выбирают и как это подписано.
///
/// Значение позиции обнуляемо, потому что «ничего не выбрано» бывает законным
/// ВЫБОРОМ, а не отсутствием его: у фильтра фаз это «за всю серию», и на
/// сервере он выражен ровно так же — отсутствием параметра. Числом, а не
/// параметром типа: оба потребителя выбирают по числу — номер тура и
/// идентификатор фазы, — и обобщение стоило бы дороже, чем экономит.
typedef ChipStripItem = ({int? value, String label});

/// Лента выбора: одна позиция подсвечена, при открытии лента прокручена к ней.
///
/// В ядре и без знания о том, что именно выбирают: тем же виджетом
/// переключаются туры на экранах матчей, очков и битвы клубов и фазы рейтинга в
/// таблице лиги. Подписи приходят готовыми — язык позиции знает тот, кто её
/// строит, а не лента.
///
/// Прокрутка к выбранному обязательна: в сезоне 26 туров, текущий — двадцатый с
/// чем-то, и без неё пользователь каждый раз открывает экран на первом туре, то
/// есть на матчах марта.
///
/// Чипы строятся все сразу, а не лениво, и это не расточительность, а условие
/// работоспособности прокрутки: `Scrollable.ensureVisible` требует построенный
/// элемент, а ленивый список чип двадцать пятого тура не строит — он далеко за
/// экраном. Прокрутка тогда молча не срабатывала (найдено на живых данных
/// 2026-08-30: экран открывался на первом туре, а список под ним показывал
/// матчи двадцать пятого). Двадцать шесть коротких чипов дешевле любой схемы,
/// которая возвращала бы ленивость.
class ChipStrip extends StatefulWidget {
  /// Создаёт ленту выбора.
  const ChipStrip({
    required this.items,
    required this.selected,
    required this.onSelected,
    super.key,
  });

  /// Позиции ленты в порядке показа.
  final List<ChipStripItem> items;

  /// Выбранная позиция.
  final int? selected;

  /// Вызывается при выборе позиции.
  final ValueChanged<int?> onSelected;

  @override
  State<ChipStrip> createState() => _ChipStripState();
}

class _ChipStripState extends State<ChipStrip> {
  final _chipKeys = <int?, GlobalKey>{};

  @override
  void initState() {
    super.initState();
    _scrollToSelectedAfterFrame();
  }

  @override
  void didUpdateWidget(ChipStrip oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.selected != widget.selected) _scrollToSelectedAfterFrame();
  }

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: _stripHeight,
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
        child: Row(
          spacing: AppSpacing.sm,
          children: [
            for (final item in widget.items)
              Center(
                key: _chipKeys.putIfAbsent(item.value, GlobalKey.new),
                child: ChoiceChip(
                  label: Text(item.label),
                  selected: item.value == widget.selected,
                  onSelected: (_) => widget.onSelected(item.value),
                ),
              ),
          ],
        ),
      ),
    );
  }

  void _scrollToSelectedAfterFrame() {
    // Прокручивать можно только после того, как чипы построены: до первого
    // кадра у них нет ни размеров, ни положения.
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final chipContext = _chipKeys[widget.selected]?.currentContext;
      if (chipContext == null || !mounted) return;
      Scrollable.ensureVisible(
        chipContext,
        alignment: 0.5,
        duration: const Duration(milliseconds: 200),
      );
    });
  }
}
