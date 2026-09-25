import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';

/// Битва клубов: встречи тура и таблица серии (неделя 12, `PROPOSALS.md` §1).
///
/// Кеша нет — по той же причине, что у расшифровки очков: средний балл клуба
/// считается от итогов тура, которые пересчёт переписывает каждые пять минут
/// живого тура, а таблица серии — производная от тех же итогов. Показанная из
/// кеша встреча спорила бы с числом, которое рядом на этом же экране
/// показывает таблица.
///
/// Команда пользователя здесь не нужна: битва — публичное знание серии, и тому,
/// кто ещё не собрал состав, сервер отвечает встречами и пустым `my_club`
/// (`v1_client.dart`, комментарий к точке). Значит и ветки `team_not_found`,
/// которая есть у лиг, здесь быть не должно.
class ClubBattleRepository {
  /// Создаёт репозиторий.
  ClubBattleRepository({required this.api});

  /// Клиент API.
  final QflApi api;

  /// Встречи клубов в туре [round] — номером тура в серии.
  Future<RoundClubBattle> fetchRound(int round) =>
      callApi(() => api.v1.v1FantasyRoundsClubBattleRetrieve(round: round));

  /// Таблица битвы за серию.
  ///
  /// Не листается: строк столько, сколько клубов в сезоне (`v1_client.dart`).
  Future<List<ClubBattleRow>> fetchStandings() =>
      callApi(() => api.v1.v1FantasyClubBattleStandingsList());
}
