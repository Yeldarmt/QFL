import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_colors.dart';

/// Цвет слота эмблемы команды.
///
/// Контракт отдаёт имя слота, а не `#RRGGBB` (`fantasy/emblem.py`), и значение
/// слота живёт здесь — там же, где остальные цвета приложения (CLAUDE.md).
/// Так набор эмблем меняет вид вместе с темой, а не вместе с базой.
///
/// Незнакомый слот приезжает `$unknown` — генератор сводит к нему всё, чего в
/// схеме на момент сборки не было. Это штатный случай: сервер вправе добавить
/// цвет до того, как приложение обновится, и команда тогда показывается
/// стальной, а не пропадает с экрана.
Color emblemColorOf(EmblemColorEnum color) => switch (color) {
  EmblemColorEnum.gold => AppColors.emblemGold,
  EmblemColorEnum.crimson => AppColors.emblemCrimson,
  EmblemColorEnum.azure => AppColors.emblemAzure,
  EmblemColorEnum.emerald => AppColors.emblemEmerald,
  EmblemColorEnum.violet => AppColors.emblemViolet,
  EmblemColorEnum.teal => AppColors.emblemTeal,
  EmblemColorEnum.orange => AppColors.emblemOrange,
  EmblemColorEnum.steel || EmblemColorEnum.$unknown => AppColors.emblemSteel,
};
