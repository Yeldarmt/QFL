import 'package:qfl/l10n/app_l10n.dart';

/// Подписи кодов начисления очков (§4.2) и ручной корректировки (§4.3).
///
/// Коды приходят строками, а не перечислением: `rule_code` в контракте —
/// `CharField`, и это правильно. Правило появляется в наборе `ScoringRules`,
/// который администратор правит без релиза (§11), и перечисление в схеме
/// означало бы, что клиент разбирает ответ сервера в `$unknown` при первом же
/// новом правиле.
///
/// Перевод кода в подпись — явный `switch`, как в `enum_labels.dart` и
/// `error_labels.dart`. Ключ локали НЕ склеивается из кода
/// (`'rule_$code'`): такой ключ не проверяется ни компилятором, ни `gen-l10n`,
/// и опечатка всплывает у пользователя, а не на сборке.
///
/// **Незнакомый код показывается общей подписью, а не пропускается.** Причина
/// не в админке: `rules.validate_rules` отклоняет любой код вне перечисления
/// `RuleCode`, и завести правило, которого клиент не знает, из админки нельзя
/// (проверено на kickoff этапа 6 недели 6 — план недели утверждал обратное).
/// Причина в разнице версий: перечисление на сервере вырастает релизом раньше,
/// чем обновится приложение. Пропущенная строка ломала бы сходимость суммы с
/// итогом — то есть ровно то, ради чего расшифровка и делается (§4.3).
String ruleCodeLabel(String code, AppL10n l10n) => switch (code) {
  // Время на поле (§4.2).
  'appearance' => l10n.ruleAppearance,
  'played_60' => l10n.rulePlayed60,

  // Атака.
  'goal' => l10n.ruleGoal,
  'assist' => l10n.ruleAssist,

  // Оборона.
  'clean_sheet' => l10n.ruleCleanSheet,
  'goals_conceded' => l10n.ruleGoalsConceded,
  'saves' => l10n.ruleSaves,
  'penalty_saved' => l10n.rulePenaltySaved,

  // Нарушения и промахи.
  'penalty_missed' => l10n.rulePenaltyMissed,
  'yellow_card' => l10n.ruleYellowCard,
  'second_yellow' => l10n.ruleSecondYellow,
  'red_card' => l10n.ruleRedCard,
  'own_goal' => l10n.ruleOwnGoal,

  // Правилом начисления не является: очки поправил человек (§4.3).
  'manual_adjustment' => l10n.ruleManualAdjustment,

  _ => l10n.unknownCode,
};
