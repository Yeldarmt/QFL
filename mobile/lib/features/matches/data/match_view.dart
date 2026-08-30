/// Разбор ответа `/matches/{id}/` в то, что рисует экран матча (§2.1).
///
/// Логика живёт здесь, а не в виджетах (CLAUDE.md): «кто вышел на замену»,
/// «чей это гол» и «сколько у команды карточек» — правила игры, а не
/// оформление, и проверяются они тестом без единого кадра.
library;

import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/positions.dart';


/// Сторона матча.
enum MatchSide {
  /// Хозяева.
  home,

  /// Гости.
  away;

  /// Противоположная сторона.
  MatchSide get opposite => this == home ? away : home;
}

/// Событие таймлайна с разрешёнными именами участников.
class TimelineEvent {
  /// Создаёт событие таймлайна.
  const TimelineEvent({
    required this.event,
    required this.side,
    required this.player,
    required this.assist,
    required this.substituteIn,
  });

  /// Событие как его прислал бэкенд.
  final MatchEvent event;

  /// Команда, к которой событие относится.
  final MatchSide side;

  /// Игрок события; `null` — идентификатора нет в справочнике матча.
  final PlayerShort? player;

  /// Ассистент — только у голов.
  final PlayerShort? assist;

  /// Вышедший на поле — только у замен.
  final PlayerShort? substituteIn;
}

/// Сводка команды по событиям матча (§2.1, «базовая статистика»).
///
/// Владения и ударов источник не отдаёт вовсе, поэтому сводка считается по
/// тем событиям, что есть: выдуманный процент владения хуже, чем его
/// отсутствие.
class TeamTally {
  /// Создаёт сводку.
  const TeamTally({
    required this.goals,
    required this.yellowCards,
    required this.redCards,
    required this.substitutions,
  });

  /// Голы, засчитанные команде.
  final int goals;

  /// Жёлтые карточки, включая вторую жёлтую.
  final int yellowCards;

  /// Красные карточки, включая удаление по второй жёлтой.
  final int redCards;

  /// Замены.
  final int substitutions;
}

/// Игрок в составе матча вместе с тем, что с ним произошло по ходу игры.
class LineupEntry {
  /// Создаёт строку состава.
  const LineupEntry({
    required this.slot,
    required this.player,
    required this.cameOnAt,
    required this.cameOffAt,
  });

  /// Заявка: номер, амплуа, признак старта и капитана.
  final LineupSlot slot;

  /// Игрок; `null` — заявка ссылается на игрока вне справочника матча.
  final PlayerShort? player;

  /// Минута выхода на поле; `null` — на поле не выходил или начинал матч.
  final int? cameOnAt;

  /// Минута ухода с поля; `null` — доиграл или не выходил.
  final int? cameOffAt;
}

/// Состав одной команды: стартовый по амплуа плюс запас.
class TeamLineup {
  /// Создаёт состав команды.
  const TeamLineup({
    required this.formation,
    required this.coach,
    required this.starters,
    required this.substitutes,
  });

  /// Схема вида «4-2-3-1»; пусто — источник её не прислал.
  final String? formation;

  /// Главный тренер; пусто — источник его не прислал.
  final String? coach;

  /// Стартовый состав, сгруппированный по амплуа от ворот к атаке.
  final List<(PositionEnum, List<LineupEntry>)> starters;

  /// Запас в порядке, заданном бэкендом.
  final List<LineupEntry> substitutes;

  /// В составе нет ни одного игрока — заявки ещё не опубликованы.
  bool get isEmpty => starters.isEmpty && substitutes.isEmpty;
}

/// Справочник участников матча по идентификатору.
///
/// В `players[]` бэкенд кладёт и заявленных, и участников событий
/// (`apps/matches/services.match_participants`), поэтому подписать таймлайн
/// есть чем даже для игрока, которого нет в заявке.
Map<int, PlayerShort> playersById(MatchDetail match) => {
      for (final player in match.players) player.id: player,
    };

/// Сторона, к которой относится команда [teamId].
///
/// Незнакомый идентификатор считается гостевым только в теории: команды в
/// событии всегда одна из двух играющих. Проверка идёт по хозяевам, потому
/// что именно их идентификатор известен точно.
MatchSide sideOf(MatchDetail match, int teamId) =>
    teamId == match.homeTeam.id ? MatchSide.home : MatchSide.away;

/// События матча по минутам, с именами вместо идентификаторов (§2.1).
///
/// Отменённые после VAR события остаются в ленте: §4.3 требует показать, что
/// гол отменён, а не сделать вид, что его не было.
List<TimelineEvent> matchTimeline(MatchDetail match) {
  final players = playersById(match);

  return [
    for (final event in _byMinuteThenOrder(match.events))
      TimelineEvent(
        event: event,
        side: sideOf(match, event.team),
        player: players[event.player],
        // Ассистент показывается только у голов, а `related_player` — только
        // у замен, и это не косметика: одно и то же поле означает разное по
        // типам события. У гола `related_player` — пропустивший вратарь
        // (`apps/matches/models.py`), и рядом с автором гола стояло бы имя
        // вратаря соперника, будто это он забил.
        assist: _isGoal(event.eventType) ? players[event.assistPlayer] : null,
        substituteIn: event.eventType == EventTypeEnum.substitution
            ? players[event.relatedPlayer]
            : null,
      ),
  ];
}

/// Сводка команды [side] по событиям матча.
///
/// Гол в свои ворота засчитывается сопернику — иначе сводка разошлась бы со
/// счётом в шапке того же экрана. Правило проверено на всех 176 сыгранных
/// матчах сезона: подсчёт по нему совпал со счётом матча без единого
/// расхождения (`test/features/matches/match_view_test.dart`,
/// `test/live/backend_smoke_test.dart`).
///
/// Отменённые события не считаются нигде: отменённый гол не гол.
TeamTally tallyFor(MatchDetail match, MatchSide side) {
  var goals = 0;
  var yellowCards = 0;
  var redCards = 0;
  var substitutions = 0;

  for (final event in match.events) {
    if (event.isVoided ?? false) continue;
    final eventSide = sideOf(match, event.team);

    switch (event.eventType) {
      case EventTypeEnum.goal:
      case EventTypeEnum.penaltyGoal:
        if (eventSide == side) goals++;
      case EventTypeEnum.ownGoal:
        if (eventSide == side.opposite) goals++;
      case EventTypeEnum.yellowCard:
        if (eventSide == side) yellowCards++;
      case EventTypeEnum.secondYellow:
        // Вторая жёлтая — это и предупреждение, и удаление: источник отдаёт
        // её отдельным событием, а не парой (`apps/matches/models.py`).
        // Считать её только красной значило бы потерять карточку в сводке.
        if (eventSide == side) {
          yellowCards++;
          redCards++;
        }
      case EventTypeEnum.redCard:
        if (eventSide == side) redCards++;
      case EventTypeEnum.substitution:
        if (eventSide == side) substitutions++;
      case EventTypeEnum.penaltyMissed:
      case EventTypeEnum.$unknown:
        break;
    }
  }

  return TeamTally(
    goals: goals,
    yellowCards: yellowCards,
    redCards: redCards,
    substitutions: substitutions,
  );
}

/// Состав команды [side] со стрелками замен (§2.1).
TeamLineup lineupFor(MatchDetail match, MatchSide side) {
  final players = playersById(match);
  final teamId =
      side == MatchSide.home ? match.homeTeam.id : match.awayTeam.id;
  final substitutions = _substitutionMinutes(match);

  final entries = [
    for (final slot in match.lineups)
      if (slot.team == teamId)
        LineupEntry(
          slot: slot,
          player: players[slot.player],
          cameOnAt: substitutions.on[slot.player],
          cameOffAt: substitutions.off[slot.player],
        ),
  ];

  return TeamLineup(
    formation:
        side == MatchSide.home ? match.homeFormation : match.awayFormation,
    coach: side == MatchSide.home ? match.homeCoach : match.awayCoach,
    starters: groupByPosition(
      entries.where((entry) => entry.slot.isStarter),
      (entry) => entry.slot.position,
    ),
    substitutes:
        entries.where((entry) => !entry.slot.isStarter).toList(growable: false),
  );
}

/// Минуты выходов и уходов с поля по идентификатору игрока.
///
/// В событии замены `player` — ушедший с поля, `related_player` — вышедший
/// (`apps/matches/models.py`; на живых данных сезона `player` неизменно
/// стартовый, а `related_player` — запасной). Перепутать их местами значит
/// показать в составе, что стартовый игрок вышел на замену самому себе.
({Map<int, int> on, Map<int, int> off}) _substitutionMinutes(
  MatchDetail match,
) {
  final on = <int, int>{};
  final off = <int, int>{};

  for (final event in match.events) {
    if (event.eventType != EventTypeEnum.substitution) continue;
    if (event.isVoided ?? false) continue;
    off[event.player] = event.minute;
    final comingOn = event.relatedPlayer;
    if (comingOn != null) on[comingOn] = event.minute;
  }

  return (on: on, off: off);
}

bool _isGoal(EventTypeEnum type) =>
    type == EventTypeEnum.goal ||
    type == EventTypeEnum.penaltyGoal ||
    type == EventTypeEnum.ownGoal;

/// Лента по минутам, а при равной минуте — в порядке, заданном бэкендом.
///
/// Позиция в ответе входит в ключ сортировки не для красоты: `List.sort`
/// устойчивости не обещает, а двойная замена на 63-й минуте (такие в данных
/// сезона есть) при перестановке местами читалась бы как разные замены при
/// каждом открытии экрана.
///
/// Тайм в ключ не входит: минута сквозная через весь матч (второй тайм идёт
/// с 46-й), и сортировка по паре «тайм, минута» ничего не меняла бы, зато
/// ломалась бы на событии без тайма.
List<MatchEvent> _byMinuteThenOrder(List<MatchEvent> events) {
  final indexed = events.indexed.toList()
    ..sort((a, b) {
      final byMinute = a.$2.minute.compareTo(b.$2.minute);
      return byMinute != 0 ? byMinute : a.$1.compareTo(b.$1);
    });
  return [for (final (_, event) in indexed) event];
}
