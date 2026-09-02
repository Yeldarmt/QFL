import 'package:qfl/api/export.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подпись лиги в списке: имя мини-лиги либо собранная клиентом подпись (§4.4).
///
/// Имя приходит только у мини-лиги, и это решение бэкенда, а не экономия
/// полей (`LeagueSerializer` в `apps/fantasy/serializers.py`): подпись общей и
/// клубной лиги — строка интерфейса, а строки интерфейса живут в ARB и
/// переводятся (§3.1). Отдай их сервер — в казахском интерфейсе появилось бы
/// русское «Общая лига», которое неоткуда перевести.
///
/// Клубная подпись склеивается с названием клуба, и название берётся из
/// `club.name` — оно уже на языке запроса (`Accept-Language`), а не выбирается
/// здесь из трёх полей.
extension LeagueTitle on League {
  /// Подпись лиги на текущем языке.
  String title(AppL10n l10n) => switch (kind) {
    LeagueKindEnum.global => l10n.leagueKindGlobal,
    LeagueKindEnum.club => switch (club) {
      final club? => l10n.leagueKindClubOf(club.name),
      // Клубная лига без клуба — расхождение контракта и базы, а не состояние
      // экрана: подпись без названия честнее пустой строки.
      null => l10n.leagueKindClub,
    },
    // Имя мини-лиги обязательно на стороне сервера (констрейнт
    // `fantasyleague_mini_fields_only`), но в контракте поле обнуляемо на все
    // три вида — поэтому пустое имя подписывается видом, а не пропадает.
    LeagueKindEnum.mini => name ?? l10n.leagueKindMini,
    LeagueKindEnum.$unknown => name ?? l10n.unknownCode,
  };
}
