import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Куда строка сдвинулась за тур: стрелка с подписью для скринридера.
///
/// В ядре, а не в таблице: подъём и падение показывают две таблицы —
/// турнирная (§2.2, изменение места приходит от источника) и таблица лиги
/// (§4.4, изменение считает бэкенд). Пока виджет жил в турнирной, копия в лиге
/// разошлась с ним сразу же: у неё была подпись для скринридера, а у оригинала
/// нет, то есть в одной таблице направление читалось только цветом.
///
/// Пусто, пока сравнивать не с чем: `null` означает «предыдущего тура не
/// было», и стрелка без направления читалась бы как «место не менялось» — а
/// это другое состояние. Ноль тоже показывается пустотой: «остался на месте» —
/// отсутствие движения, и знак в каждой строке был бы шумом.
///
/// Цвет — не единственный носитель смысла: у стрелки есть форма, а у неё
/// подпись. Цветом одним отрезало бы восемь процентов мужчин с дальтонизмом.
class PlaceChange extends StatelessWidget {
  /// Создаёт знак изменения места; [change] — на сколько мест поднялась строка.
  const PlaceChange({required this.change, super.key});

  /// Насколько поднялась строка: положительное — вверх, `null` — сравнивать
  /// не с чем.
  final int? change;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final change = this.change;
    if (change == null || change == 0) return const SizedBox.shrink();

    final isUp = change > 0;
    return Semantics(
      // Своим узлом, а не аннотацией к строке: без `container` подпись слилась
      // бы с номером места и названием в один текст, и скринридер прочитал бы
      // «1 2 орын жоғарылады».
      container: true,
      label: isUp ? l10n.placeChangeUp(change) : l10n.placeChangeDown(-change),
      child: Icon(
        isUp ? Icons.arrow_drop_up : Icons.arrow_drop_down,
        size: AppSizes.placeChangeIcon,
        color: isUp ? theme.colorScheme.primary : theme.colorScheme.error,
      ),
    );
  }
}
