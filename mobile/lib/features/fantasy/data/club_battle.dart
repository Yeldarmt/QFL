import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/match_result.dart';

/// Сторона встречи: клуб из справочника, его средний балл и число болельщиков.
///
/// [average] пуст, когда считать не из чего, и это не ноль: ноль означал бы
/// «болельщики сыграли и не набрали» (`ClubSide` контракта).
@immutable
class BattleSide {
  /// Создаёт сторону встречи.
  const BattleSide({
    required this.club,
    required this.average,
    required this.fans,
  });

  /// Клуб — из справочника, а не из ответа битвы.
  ///
  /// Контракт везёт клуб идентификатором (`ClubSide.club`), потому что
  /// справочник клиент держит целиком и кеширует; тем же приёмом разбираются
  /// пары тура (`RoundOpponents`).
  final Team club;

  /// Средний балл болельщиков клуба за тур; `null` — за клуб никто не играл.
  final int? average;

  /// Сколько болельщиков клуба сыграли в туре.
  final int fans;
}

/// Встреча двух клубов в туре, разобранная для экрана.
@immutable
class BattleMeeting {
  /// Создаёт встречу.
  const BattleMeeting({
    required this.match,
    required this.home,
    required this.away,
    required this.outcome,
  });

  /// Матч календаря, в котором клубы встретились по-настоящему.
  final int match;

  /// Хозяева.
  final BattleSide home;

  /// Гости.
  final BattleSide away;

  /// Исход стороной поля, как его отдаёт контракт.
  final OutcomeEnum outcome;

  /// Сторона клуба [clubId]; `null` — клуб во встрече не участвует.
  BattleSide? sideOf(int clubId) => switch (clubId) {
    _ when home.club.id == clubId => home,
    _ when away.club.id == clubId => away,
    _ => null,
  };

  /// Встреча состоялась, и её средние идут в зачёт.
  ///
  /// Средние приходят и у НЕсостоявшейся встречи — бэкенд считает их по тем
  /// болельщикам, что сыграли, и только потом отбрасывает встречу по порогу
  /// (`battle._meetings`). Показывать их счётом нельзя: экран говорил бы
  /// «35:19» и тут же «встреча не состоялась» — найдено на user-review этапа 3.
  bool get isCounted => switch (outcome) {
    OutcomeEnum.home || OutcomeEnum.away || OutcomeEnum.draw => true,
    OutcomeEnum.upcoming ||
    OutcomeEnum.skipped ||
    OutcomeEnum.$unknown => false,
  };

  /// Исход глазами клуба [clubId]; `null` — считать нечего.
  ///
  /// Нечего считать в трёх случаях, и все три штатные: тур ещё не сыгран,
  /// встреча не состоялась по порогу, клуб в этой встрече не играет.
  ///
  /// Контракт отдаёт исход стороной поля (`home`/`away`/`draw`) — так его
  /// считает бэкенд, и так он не зависит от того, кто спрашивает. Экрану же
  /// нужен ответ про свой клуб: «победа» читается на строке клуба, а «победа
  /// хозяев» требует сначала вспомнить, кто здесь хозяин.
  MatchResult? resultFor(int clubId) {
    final isHome = home.club.id == clubId;
    if (!isHome && away.club.id != clubId) return null;

    return switch (outcome) {
      OutcomeEnum.draw => MatchResult.draw,
      OutcomeEnum.home => isHome ? MatchResult.win : MatchResult.loss,
      OutcomeEnum.away => isHome ? MatchResult.loss : MatchResult.win,
      OutcomeEnum.upcoming ||
      OutcomeEnum.skipped ||
      OutcomeEnum.$unknown => null,
    };
  }
}

/// Тур битвы: своя встреча отдельно от остальных.
///
/// Своя встреча вынута здесь, а не ищется в виджете: экран открывается именно
/// ею, и поиск по списку прямо в `build` пришлось бы повторять на каждом кадре
/// живого тура — и повторять его второй раз в шапке.
@immutable
class BattleRound {
  const BattleRound._({
    required this.round,
    required this.threshold,
    required this.myClub,
    required this.mine,
    required this.others,
  });

  /// Разбирает ответ [battle] по справочнику клубов [clubs].
  ///
  /// Встреча, чей клуб справочнику неизвестен, выбрасывается целиком:
  /// подписать её нечем, а строка без названия — не строка. Справочник у
  /// нового пользователя доезжает не мгновенно, и это ровно тот случай (то же
  /// правило у `RoundOpponents.of`).
  factory BattleRound.of({
    required RoundClubBattle battle,
    required List<Team> clubs,
  }) {
    final byId = {for (final club in clubs) club.id: club};

    BattleSide? side(ClubSide source) {
      final club = byId[source.club];
      return club == null
          ? null
          : BattleSide(
              club: club,
              average: source.average,
              fans: source.fans,
            );
    }

    final meetings = <BattleMeeting>[];
    for (final meeting in battle.meetings) {
      final home = side(meeting.home);
      final away = side(meeting.away);
      if (home == null || away == null) continue;
      meetings.add(
        BattleMeeting(
          match: meeting.match,
          home: home,
          away: away,
          outcome: meeting.outcome,
        ),
      );
    }

    final myClub = battle.myClub;
    // `firstWhereOrNull` завёл бы ради одной строки зависимость `collection`
    // (§11: не добавлять пакет, если задача решается двадцатью строками).
    BattleMeeting? mine;
    if (myClub != null) {
      for (final meeting in meetings) {
        if (meeting.sideOf(myClub) != null) {
          mine = meeting;
          break;
        }
      }
    }

    return BattleRound._(
      round: battle.round,
      threshold: battle.threshold,
      myClub: myClub == null ? null : byId[myClub],
      mine: mine,
      others: [
        for (final meeting in meetings)
          if (meeting != mine) meeting,
      ],
    );
  }

  /// Номер тура серии.
  final int round;

  /// Сколько сыгравших болельщиков нужно клубу, чтобы встреча состоялась.
  final int threshold;

  /// Клуб спрашивающего в этом туре; `null` — болельщиком себя не объявил.
  ///
  /// `null` бывает и у объявившего: клуб, которого нет в справочнике, подписать
  /// нечем — тем же правилом, что и стороны встреч.
  final Team? myClub;

  /// Встреча своего клуба; `null` — клуба нет или он в туре не играет.
  final BattleMeeting? mine;

  /// Остальные встречи тура в порядке сервера.
  final List<BattleMeeting> others;
}

/// Строка таблицы серии с клубом из справочника.
@immutable
class BattleStanding {
  /// Создаёт строку таблицы.
  const BattleStanding({required this.club, required this.row});

  /// Клуб строки.
  final Team club;

  /// Числа строки, как их отдал сервер.
  final ClubBattleRow row;
}

/// Таблица серии по строкам [rows] и справочнику клубов [clubs].
///
/// Порядок сервера сохраняется: места считает он (`battle._placed`), и
/// пересортировка на клиенте была бы вторым ответом на тот же вопрос.
List<BattleStanding> battleStandings({
  required List<ClubBattleRow> rows,
  required List<Team> clubs,
}) {
  final byId = {for (final club in clubs) club.id: club};

  return [
    for (final row in rows)
      if (byId[row.club] case final club?) BattleStanding(club: club, row: row),
  ];
}
