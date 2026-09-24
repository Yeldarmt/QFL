import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';

/// Соперник клуба в туре: с кем играет и на чьём поле.
@immutable
class Opponent {
  /// Создаёт соперника.
  const Opponent({
    required this.club,
    required this.isAway,
    this.difficulty,
  });

  /// Клуб соперника — из справочника, а не из строки состава.
  ///
  /// Пары тура приходят идентификаторами (решение kickoff этапа 1 недели 10):
  /// клуб соперника в ответе фэнтези не лежит вовсе, и достать его название
  /// можно только из справочника, который клиент и так держит целиком.
  final Team club;

  /// Матч у клуба на чужом поле.
  final bool isAway;

  /// Сложность этого матча, 1–5; `null` — таблицы сезона или шкалы ещё нет.
  ///
  /// Число считает бэкенд (`apps/standings/difficulty.py`), клиент только
  /// красит его: соперника показывают три экрана, и «одинаковое число во всех
  /// трёх» держится на одном источнике, а не на трёх одинаковых расчётах.
  /// Сложность СВОЯ у каждой стороны пары — лидер, приехавший к аутсайдеру,
  /// видит лёгкий матч, аутсайдер в той же паре тяжёлый.
  final int? difficulty;
}

/// Соперники клубов в туре — по парам тура и справочнику клубов.
///
/// Чистая структура, а не разбор пар прямо в карточке: пар в туре восемь, а
/// карточек пятнадцать, и поиск по списку на каждой из них — пятнадцать
/// проходов по восьми парам на каждый кадр поля. Здесь это один проход и
/// поиск по ключу.
///
/// Соперников у клуба СПИСОК, а не один: сдвоенный тур выражен самим списком
/// пар (контракт этапа 1), и клуб законно встречается в нём дважды. Пустой
/// список — тоже законное состояние: у клуба в туре матча нет.
@immutable
class RoundOpponents {
  const RoundOpponents._(this._byClub);

  /// Соперники по парам [fixtures] и справочнику [clubs].
  ///
  /// Клуб, которого нет в справочнике, соперником не становится: подписать
  /// его нечем, а скобка без названия — не подпись. Справочник у нового
  /// пользователя доезжает не мгновенно, и это ровно тот случай.
  factory RoundOpponents.of({
    required List<RoundFixture> fixtures,
    required List<Team> clubs,
  }) {
    final byId = {for (final club in clubs) club.id: club};
    final byClub = <int, List<Opponent>>{};

    void add(
      int clubId,
      int opponentId, {
      required bool isAway,
      required int? difficulty,
    }) {
      final opponent = byId[opponentId];
      if (opponent == null) return;
      byClub
          .putIfAbsent(clubId, () => <Opponent>[])
          .add(
            Opponent(club: opponent, isAway: isAway, difficulty: difficulty),
          );
    }

    for (final fixture in fixtures) {
      // Сложность берётся со СТОРОНЫ клуба, а не соперника: `homeDifficulty` —
      // насколько тяжёл матч хозяевам, то есть каков приехавший к ним гость.
      add(
        fixture.home,
        fixture.away,
        isAway: false,
        difficulty: fixture.homeDifficulty,
      );
      add(
        fixture.away,
        fixture.home,
        isAway: true,
        difficulty: fixture.awayDifficulty,
      );
    }

    return RoundOpponents._(byClub);
  }

  /// Тур, о котором ничего не известно: соперников нет ни у кого.
  static const empty = RoundOpponents._(<int, List<Opponent>>{});

  final Map<int, List<Opponent>> _byClub;

  /// Соперники клуба [clubId] в этом туре; пусто — клуб не играет.
  ///
  /// `null` вместо клуба законен: игрока, которого справочник оставил без
  /// клуба, выпускает на поле сам контракт (`SquadPlayer.club`).
  List<Opponent> of(int? clubId) =>
      clubId == null ? const [] : _byClub[clubId] ?? const [];
}
