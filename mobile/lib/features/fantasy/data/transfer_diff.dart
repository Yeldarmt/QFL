import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/positions.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/transfer_preview.dart';

/// Кто уходит и кто приходит, если сохранить правку состава сейчас.
///
/// Нужен шагу подтверждения (решение kickoff этапа 1 недели 11): штраф за
/// трансфер списывается очками и не возвращается ничем, поэтому перед записью
/// человек обязан увидеть не только цену, но и за кого он её платит.
///
/// Считается здесь, а не в листе подтверждения: это дифф двух наборов
/// идентификаторов, соединённый с прайс-листом, — то есть работа с данными, а
/// не вёрстка (§11).
///
/// Цена берётся готовой, из [TransferPreview], и второй формулы штрафа здесь
/// нет намеренно: она уже написана один раз и сверена с сервером тестом по
/// контракту.
@immutable
class TransferDiff {
  const TransferDiff._({
    required this.outgoing,
    required this.incoming,
    required this.preview,
  });

  /// Дифф набора [squad] против [baseline]; `null` — считать нечего.
  ///
  /// [preview] — `null`, когда открытого тура нет или прайс-лист ещё не
  /// подсказал состав: тогда и подтверждать нечего.
  static TransferDiff? of({
    required Set<int> squad,
    required List<int>? baseline,
    required PriceCatalog catalog,
    required TransferPreview? preview,
  }) {
    if (preview == null || baseline == null) return null;

    final before = baseline.toSet();
    return TransferDiff._(
      outgoing: _rows(before.difference(squad), catalog),
      incoming: _rows(squad.difference(before), catalog),
      preview: preview,
    );
  }

  /// Уходящие из состава — в порядке линий, от ворот к атаке.
  ///
  /// Список бывает КОРОЧЕ, чем [TransferPreview.transfers]: игрока, которого
  /// нет в прайс-листе серии, назвать нечем, и выдумывать ему строку нельзя.
  /// Число трансферов и цену при этом называет сам предпросмотр — он считает
  /// их по идентификаторам и от полноты каталога не зависит.
  final List<PlayerPrice> outgoing;

  /// Приходящие в состав — в том же порядке.
  final List<PlayerPrice> incoming;

  /// Во сколько обойдётся правка.
  final TransferPreview preview;

  /// Строки прайс-листа игроков [ids] в порядке линий, затем по фамилии.
  ///
  /// Порядок задан явно, потому что вход — множество: без сортировки лист
  /// подтверждения перечислял бы одних и тех же игроков по-разному от кадра к
  /// кадру.
  static List<PlayerPrice> _rows(Set<int> ids, PriceCatalog catalog) {
    return [for (final id in ids) ?catalog[id]]..sort((a, b) {
      final line = positionOrder
          .indexOf(a.position)
          .compareTo(positionOrder.indexOf(b.position));
      return line != 0 ? line : a.player.lastName.compareTo(b.player.lastName);
    });
  }
}
