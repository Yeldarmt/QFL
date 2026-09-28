import 'package:flutter/material.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Счёт двух сторон одной строкой; нет чисел — прочерк.
///
/// В ядре, потому что рецепт пишут три места: шапка матча (§2.1), карточка
/// встречи битвы клубов и её же компактная строка. Разошлись копии сразу:
/// битва печатала разделитель с пробелами, а шапка — без, хотя карточка битвы
/// в собственной доке объявлена раскладкой шапки матча (находка ds-parity на
/// этапе 3 недели 12).
///
/// Разделитель живёт в ARB (`matchScore`), а не склеивается в коде: он тоже
/// текст (CLAUDE.md). Прочерк — общий `valueMissing`.
///
/// Пусто и ноль — разные состояния, и виджет их не путает: `null` означает
/// «счёта нет» (матч не начинался, за клуб в туре никто не играл), а ноль
/// читался бы как «сыграли и не набрали».
class ScoreText extends StatelessWidget {
  /// Создаёт счёт сторон.
  const ScoreText({
    required this.home,
    required this.away,
    this.style,
    super.key,
  });

  /// Числа хозяев; `null` — считать нечего.
  final int? home;

  /// Числа гостей; `null` — считать нечего.
  final int? away;

  /// Начертание; `null` — то, что задал родитель.
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final home = this.home;
    final away = this.away;

    return Text(
      home == null || away == null
          ? l10n.valueMissing
          : l10n.matchScore(home, away),
      textAlign: TextAlign.center,
      style: style,
    );
  }
}
