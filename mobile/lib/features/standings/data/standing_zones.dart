import 'package:qfl/api/export.dart';

/// Зона, в которую попадает место [position], или `null` — если зон нет.
///
/// Зона ищется по диапазону `position_from..position_to` из `/config/`, а не
/// по полю `Standing.zone`, и это решение по факту, а не по вкусу: код зоны в
/// строке таблицы приходит от внешнего источника
/// (`apps/providers/kff/parsers.py:338` → `apps/ingest/mappers.py:424`), а
/// границы и цвета настраивает администратор в справочнике
/// (`apps/standings/models.py:66-90`). На живых данных коды расходятся —
/// строки отдают `euro_cups`, а справочник знает `champions_league` и
/// `conference_league`, — и поиск по коду оставил бы еврокубковые места без
/// цвета. Кроме того, только диапазоны дают требование §2.2: администратор
/// сдвинул границы — клиент показал новые без переустановки.
StandingZone? zoneForPosition(List<StandingZone> zones, int position) {
  for (final zone in zones) {
    if (position >= zone.positionFrom && position <= zone.positionTo) {
      return zone;
    }
  }
  return null;
}
