import 'package:qfl/api/export.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подписи к кодам, которые бэкенд отдаёт без человекочитаемых названий.
///
/// Так и задумано: `apps/matches/serializers.py:1-5` отдаёт коды намеренно,
/// иначе русские `get_*_display()` попали бы в казахский интерфейс.
///
/// Каждый перевод кода в подпись — явный `switch`. Ключ локали НЕ собирается
/// из значения (`'matchStatus_${status.name}'`): такой ключ не проверяется ни
/// компилятором, ни `gen-l10n`, и опечатка всплывает у пользователя, а не на
/// сборке.
///
/// Незнакомый код сводится генератором к `$unknown`, и **исходная строка при
/// этом теряется** (`json == null`), поэтому фолбэк — общая подпись из ARB,
/// а не сам код: показать его физически нечем.
extension MatchStatusLabel on StatusEnum {
  /// Подпись статуса матча на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        StatusEnum.scheduled => l10n.matchStatusScheduled,
        StatusEnum.live => l10n.matchStatusLive,
        StatusEnum.halftime => l10n.matchStatusHalftime,
        StatusEnum.finished => l10n.matchStatusFinished,
        StatusEnum.postponed => l10n.matchStatusPostponed,
        StatusEnum.technicalDefeat => l10n.matchStatusTechnicalDefeat,
        StatusEnum.$unknown => l10n.unknownCode,
      };
}

/// Подпись амплуа игрока.
extension PlayerPositionLabel on PositionEnum {
  /// Подпись амплуа на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        PositionEnum.gk => l10n.positionGoalkeeper,
        PositionEnum.def => l10n.positionDefender,
        PositionEnum.mid => l10n.positionMidfielder,
        PositionEnum.fwd => l10n.positionForward,
        PositionEnum.$unknown => l10n.unknownCode,
      };
}

/// Подпись события матча.
extension MatchEventLabel on EventTypeEnum {
  /// Подпись типа события на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        EventTypeEnum.goal => l10n.eventGoal,
        EventTypeEnum.penaltyGoal => l10n.eventPenaltyGoal,
        EventTypeEnum.penaltyMissed => l10n.eventPenaltyMissed,
        EventTypeEnum.ownGoal => l10n.eventOwnGoal,
        EventTypeEnum.yellowCard => l10n.eventYellowCard,
        EventTypeEnum.secondYellow => l10n.eventSecondYellow,
        EventTypeEnum.redCard => l10n.eventRedCard,
        EventTypeEnum.substitution => l10n.eventSubstitution,
        EventTypeEnum.$unknown => l10n.unknownCode,
      };
}

/// Подпись типа газона.
extension FieldTypeLabel on FieldTypeEnum {
  /// Подпись покрытия поля на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        FieldTypeEnum.natural => l10n.fieldTypeNatural,
        FieldTypeEnum.artificial => l10n.fieldTypeArtificial,
        FieldTypeEnum.hybrid => l10n.fieldTypeHybrid,
        FieldTypeEnum.$unknown => l10n.unknownCode,
      };
}

/// Подпись вида турнира.
///
/// Тип назван `TournamentKindEnum`, а не `KindEnum`: с появлением лиг (§4.4)
/// полей `kind` в схеме стало два, и генератор развёл их по имени владельца.
/// Значения на проводе прежние — переименование живёт в Dart-моделях и
/// контракта не меняет.
extension TournamentKindLabel on TournamentKindEnum {
  /// Подпись вида турнира на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        TournamentKindEnum.league => l10n.tournamentKindLeague,
        TournamentKindEnum.cup => l10n.tournamentKindCup,
        TournamentKindEnum.$unknown => l10n.unknownCode,
      };
}

/// Название фишки (§4.1).
///
/// В ядре, а не в листе фишек: с экраном очков её называют два экрана — лист
/// включения и строка сыгранной фишки в расшифровке, — и вторая копия `switch`
/// разошлась бы с первой на переименовании.
extension ChipLabel on ChipEnum {
  /// Название фишки на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        ChipEnum.tripleCaptain => l10n.fantasyChipTripleCaptain,
        ChipEnum.benchBoost => l10n.fantasyChipBenchBoost,
        ChipEnum.wildcard => l10n.fantasyChipWildcard,
        ChipEnum.$unknown => l10n.unknownCode,
      };
}

/// Статус тура фэнтези (§4.3): что сейчас с его очками.
extension FantasyRoundStatusLabel on FantasyRoundStatusEnum {
  /// Короткая подпись статуса.
  String label(AppL10n l10n) => switch (this) {
        FantasyRoundStatusEnum.upcoming => l10n.fantasyRoundStatusUpcoming,
        FantasyRoundStatusEnum.locked => l10n.fantasyRoundStatusLocked,
        FantasyRoundStatusEnum.live => l10n.fantasyRoundStatusLive,
        FantasyRoundStatusEnum.provisional =>
          l10n.fantasyRoundStatusProvisional,
        FantasyRoundStatusEnum.valueFinal => l10n.fantasyRoundStatusFinal,
        FantasyRoundStatusEnum.$unknown => l10n.unknownCode,
      };

  /// Что статус означает для очков; `null` — объяснять нечего.
  ///
  /// Есть не у всех: «открыт» и «закрыт» говорят о правках состава, а не об
  /// очках, и на экране очков объяснять там нечего — до первого матча их просто
  /// нет.
  String? body(AppL10n l10n) => switch (this) {
        FantasyRoundStatusEnum.live => l10n.fantasyRoundStatusLiveBody,
        FantasyRoundStatusEnum.provisional =>
          l10n.fantasyRoundStatusProvisionalBody,
        FantasyRoundStatusEnum.valueFinal => l10n.fantasyRoundStatusFinalBody,
        _ => null,
      };
}

/// Готовность игрока к ближайшему туру (§4.3).
extension AvailabilityStatusLabel on AvailabilityStatusEnum {
  /// Подпись статуса готовности на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        AvailabilityStatusEnum.fit => l10n.availabilityStatusFit,
        AvailabilityStatusEnum.doubtful => l10n.availabilityStatusDoubtful,
        AvailabilityStatusEnum.injured => l10n.availabilityStatusInjured,
        AvailabilityStatusEnum.suspended => l10n.availabilityStatusSuspended,
        AvailabilityStatusEnum.$unknown => l10n.unknownCode,
      };

  /// Пропускает ли игрок тур с этим статусом.
  ///
  /// Только дисквалификация: она означает пропуск наверняка — матч после
  /// удаления игрок не играет по регламенту. Травма и «под вопросом» —
  /// сведения о риске, а не факт, и выдавать их за пропуск значило бы
  /// отговаривать от игрока, который выйдет в основе.
  bool get missesRound => this == AvailabilityStatusEnum.suspended;
}

/// На чём стоит показанный статус готовности.
extension AvailabilityOriginLabel on AvailabilityOriginEnum {
  /// Подпись источника статуса на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        AvailabilityOriginEnum.manual => l10n.availabilityOriginManual,
        AvailabilityOriginEnum.derived => l10n.availabilityOriginDerived,
        AvailabilityOriginEnum.source => l10n.availabilityOriginSource,
        AvailabilityOriginEnum.$unknown => l10n.unknownCode,
      };
}

/// Подпись символа эмблемы команды.
///
/// Нужна не для показа рядом с картинкой, а для того, чтобы витрина выбора
/// звучала: восемьдесят вариантов эмблемы скринридеру иначе читаются
/// восьмьюдесятью одинаковыми кнопками.
extension EmblemSymbolLabel on EmblemSymbolEnum {
  /// Название символа на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        EmblemSymbolEnum.shield => l10n.emblemSymbolShield,
        EmblemSymbolEnum.ball => l10n.emblemSymbolBall,
        EmblemSymbolEnum.star => l10n.emblemSymbolStar,
        EmblemSymbolEnum.flame => l10n.emblemSymbolFlame,
        EmblemSymbolEnum.bolt => l10n.emblemSymbolBolt,
        EmblemSymbolEnum.mountain => l10n.emblemSymbolMountain,
        EmblemSymbolEnum.leopard => l10n.emblemSymbolLeopard,
        EmblemSymbolEnum.anchor => l10n.emblemSymbolAnchor,
        EmblemSymbolEnum.sun => l10n.emblemSymbolSun,
        EmblemSymbolEnum.diamond => l10n.emblemSymbolDiamond,
        EmblemSymbolEnum.$unknown => l10n.unknownCode,
      };
}

/// Подпись цвета эмблемы команды.
extension EmblemColorLabel on EmblemColorEnum {
  /// Название цвета на текущем языке.
  String label(AppL10n l10n) => switch (this) {
        EmblemColorEnum.gold => l10n.emblemColorGold,
        EmblemColorEnum.crimson => l10n.emblemColorCrimson,
        EmblemColorEnum.azure => l10n.emblemColorAzure,
        EmblemColorEnum.emerald => l10n.emblemColorEmerald,
        EmblemColorEnum.violet => l10n.emblemColorViolet,
        EmblemColorEnum.teal => l10n.emblemColorTeal,
        EmblemColorEnum.orange => l10n.emblemColorOrange,
        EmblemColorEnum.steel => l10n.emblemColorSteel,
        EmblemColorEnum.$unknown => l10n.unknownCode,
      };
}
