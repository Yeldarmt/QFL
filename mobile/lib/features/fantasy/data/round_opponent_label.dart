import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подписи соперника на карточке места: короткая на экран, полная — вслух.
///
/// Отдельно от `RoundOpponents` по той же причине, что `SquadProblemLabel` от
/// `SquadProblem`: сама структура о языке интерфейса не знает и знать не
/// должна — её строит провайдер, а переводит виджет.
extension RoundOpponentLabel on Opponent {
  /// Подпись под фамилией: короткое имя клуба и сторона поля.
  ///
  /// Короткое имя, если оно у клуба есть, иначе название целиком: карточка
  /// шириной 96 точек, и трёхбуквенных кодов клубов КПЛ у нас нет как данных
  /// — `short_name` заполняется только из админки (решение 3 kickoff этапа 3
  /// недели 10). Выдумывать код из названия здесь нельзя: «Жетісу» и «Жеңіс»
  /// дали бы один и тот же.
  String label(AppL10n l10n) {
    final short = club.shortName ?? '';
    final name = short.isEmpty ? club.name : short;
    return isAway
        ? l10n.fantasySlotOpponentAway(name)
        : l10n.fantasySlotOpponentHome(name);
  }

  /// Как соперник звучит скринридеру: название клуба целиком и словами.
  ///
  /// Буква в скобках — знак для глаза, вслух она не говорит ничего; и
  /// сокращение клуба вслух тоже: «АСТ» читается по буквам.
  String semanticsLabel(AppL10n l10n) => isAway
      ? l10n.fantasySlotOpponentAwaySemantics(club.name)
      : l10n.fantasySlotOpponentHomeSemantics(club.name);
}
