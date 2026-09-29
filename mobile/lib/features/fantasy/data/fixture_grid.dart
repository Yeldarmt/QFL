import 'package:qfl/api/export.dart';

/// Сколько туров показывает одна полоса сетки FDR.
///
/// Полосой, а не сплошной прокруткой по всей серии (решение kickoff этапа 1
/// недели 12b, как на снимке FPL): сетка — отдельный экран, а не поле, и без
/// деления на полосы шестнадцать клубов и двадцать шесть туров упёрлись бы в
/// горизонтальный скролл на телефоне шире, чем читается.
const fixtureGridBandSize = 3;

/// Туры серии, разложенные полосами по [fixtureGridBandSize] от первого тура
/// к последнему.
///
/// Отдельно от экрана: полосы листаются кнопками «Алдыңғы»/«Келесі», и без
/// чистой функции переключение между ними значило бы сортировать и резать
/// список заново на каждый кадр перерисовки.
List<List<FantasyRoundShort>> fixtureGridBands(
  List<FantasyRoundShort> rounds,
) {
  final sorted = [...rounds]..sort((a, b) => a.round.compareTo(b.round));
  return [
    for (var start = 0; start < sorted.length; start += fixtureGridBandSize)
      sorted.sublist(
        start,
        start + fixtureGridBandSize > sorted.length
            ? sorted.length
            : start + fixtureGridBandSize,
      ),
  ];
}
