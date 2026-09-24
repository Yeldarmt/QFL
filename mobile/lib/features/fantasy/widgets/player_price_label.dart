import 'package:flutter/material.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Цена игрока: цифра глазам, подпись с валютой — вслух.
///
/// Виджетом, а не двумя копиями, по той же причине, по которой существует
/// `OpponentLabel`: цену показывают карточка места и строка списка, связка
/// «число на экране, сумма словами скринридеру» в обеих была переписана
/// руками, и «4,5» вслух не значит ничего. Заодно сумма форматируется один
/// раз за отрисовку, а не дважды — прежние копии считали её и для подписи, и
/// для текста.
class PlayerPriceLabel extends StatelessWidget {
  /// Создаёт подпись цены [price] (сырое значение контракта).
  const PlayerPriceLabel({required this.price, this.style, super.key});

  /// Цена строкой, как её отдаёт контракт.
  final String price;

  /// Стиль числа; `null` — стиль по умолчанию для своего места.
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final formatted = Money.parse(price).format(l10n.localeName);

    return Semantics(
      label: l10n.fantasySlotPriceSemantics(formatted),
      child: ExcludeSemantics(
        child: Text(
          formatted,
          textAlign: style == null ? null : TextAlign.center,
          maxLines: 1,
          style: style,
        ),
      ),
    );
  }
}
