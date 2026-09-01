import 'package:qfl/features/fantasy/data/squad_draft.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подписи причин, по которым состав не принимается.
///
/// В фиче, а не в `core/l10n/`, в отличие от `error_labels.dart` и
/// `enum_labels.dart`: те переводят коды **сервера**, которые встречаются на
/// любом экране, а `SquadProblem` придуман здесь и за пределами правки состава
/// не встречается — переносить его в ядро значило бы завести там знание о
/// фэнтези.
///
/// Перевод — явный `switch`, как у обоих соседей: ключ, склеенный из имени
/// значения, не проверяется ни компилятором, ни `gen-l10n`.
extension SquadProblemLabel on SquadProblem {
  /// Подпись причины на текущем языке.
  String label(AppL10n l10n) => switch (this) {
    SquadProblem.goalkeeper => l10n.fantasySquadProblemGoalkeeper,
    SquadProblem.defenders => l10n.fantasySquadProblemDefenders,
    SquadProblem.forwards => l10n.fantasySquadProblemForwards,
    SquadProblem.captain => l10n.fantasySquadProblemCaptain,
    SquadProblem.viceCaptain => l10n.fantasySquadProblemViceCaptain,
  };
}
