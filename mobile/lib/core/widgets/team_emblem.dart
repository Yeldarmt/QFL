import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/emblem_palette.dart';
import 'package:qfl/core/theme/hex_color.dart';

/// Эмблема команды пользователя: символ набора на цвете набора.
///
/// Эмблема генерируется из двух кодов, а не загружается картинкой (решение
/// kickoff этапа 6 недели 9): загрузка означала бы своё хранилище, модерацию и
/// правовой риск чужих картинок (§11, §12). Побочно она ничего не весит и
/// ничего не ждёт от сети — на холст шеринга попадает так же надёжно, как
/// текст.
///
/// Символ — глиф шрифта Material, а не ассет: своих картинок неделя в сборку
/// не кладёт, её базлайн размера как раз меряется (§11).
///
/// Квадрат со скруглением, как у монограммы клуба, а не круг: круги на экране
/// и на холсте заняты лицами игроков (`PlayerAvatar`), и эмблема в круге
/// читалась бы шестнадцатым футболистом.
class TeamEmblem extends StatelessWidget {
  /// Создаёт эмблему из кодов контракта.
  const TeamEmblem({
    required this.symbol,
    required this.color,
    this.size = AppSizes.teamEmblem,
    super.key,
  });

  /// Символ эмблемы.
  final EmblemSymbolEnum symbol;

  /// Цвет эмблемы — слот палитры, значение берётся из `emblem_palette.dart`.
  final EmblemColorEnum color;

  /// Сторона квадрата.
  final double size;

  @override
  Widget build(BuildContext context) {
    final background = emblemColorOf(color);

    // Эмблема заменяет собой знак команды, а не подписывает её: имя стоит
    // рядом строкой, и скринридер иначе читал бы символ вторым словом — тем
    // же приёмом молчат монограмма клуба и силуэт игрока.
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: background,
          borderRadius: BorderRadius.circular(AppRadius.sm),
        ),
        child: Icon(
          iconOfEmblemSymbol(symbol),
          // Символ считается от заливки, а не берётся из темы: цвета набора
          // есть и светлые (золото), и тёмные (сталь), и белый знак на золоте
          // пропал бы.
          color: readableOn(background),
          // Знак масштабируется вместе с квадратом: эмблема стоит и в шапке,
          // и в витрине выбора, где она крупнее.
          size: size * 0.6,
        ),
      ),
    );
  }
}

/// Глиф символа эмблемы.
///
/// Незнакомый символ приезжает `$unknown` (сервер вправе добавить символ до
/// того, как приложение обновится) и показывается щитом — нейтральным знаком
/// набора, а не пустотой: пустое место на месте эмблемы выглядит поломкой.
IconData iconOfEmblemSymbol(EmblemSymbolEnum symbol) => switch (symbol) {
  EmblemSymbolEnum.ball => Icons.sports_soccer,
  EmblemSymbolEnum.star => Icons.star,
  EmblemSymbolEnum.flame => Icons.local_fire_department,
  EmblemSymbolEnum.bolt => Icons.bolt,
  EmblemSymbolEnum.mountain => Icons.landscape,
  EmblemSymbolEnum.leopard => Icons.pets,
  EmblemSymbolEnum.anchor => Icons.anchor,
  EmblemSymbolEnum.sun => Icons.wb_sunny,
  EmblemSymbolEnum.diamond => Icons.diamond,
  EmblemSymbolEnum.shield || EmblemSymbolEnum.$unknown => Icons.shield,
};
