import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_exception.dart';

/// Мои лиги, создание мини-лиги, вступление по коду и таблица (§4.4).
///
/// Кеша нет, и по той же причине, что у состава и очков: таблица лиги — не
/// справочные данные §3.4, а функция от итогов туров, которые пересчёт
/// переписывает каждые пять минут. Показанная из кеша, она спорила бы с местом,
/// которое рядом на этой же строке показывает список лиг.
///
/// Отсутствие команды здесь не ошибка загрузки: все три пути лиг спрашивают
/// команду пользователя (`views.py:81` → `own_team`) и отвечают 404 с кодом
/// `team_not_found` тому, кто её ещё не завёл. Для экрана это состояние
/// «сначала собери команду», а не сбой, поэтому список отдаёт `null` — тем же
/// приёмом, каким `MyTeamRepository` отдаёт `null` вместо 404.
class LeaguesRepository {
  /// Создаёт репозиторий.
  LeaguesRepository({required this._api});

  final QflApi _api;

  /// Мои лиги или `null`, если команды в этой серии ещё нет.
  ///
  /// Список не листается намеренно (`v1_client.dart:82-86`): лиг у человека
  /// единицы — общая, клубная и те мини-лиги, коды которых ему прислали.
  Future<List<League>?> fetchLeagues() async {
    try {
      return await callApi(() => _api.v1.v1FantasyLeaguesList());
    } on ApiDomainError catch (error) {
      if (error.code == 'team_not_found') return null;
      rethrow;
    }
  }

  /// Заводит мини-лигу с именем [name] и возвращает её вместе с кодом.
  Future<League> createLeague(String name) => callApi(
    () => _api.v1.v1FantasyLeaguesCreate(body: LeagueCreate(name: name)),
  );

  /// Вступает в мини-лигу по коду [code].
  ///
  /// Код не приводится к верхнему регистру и не чистится от пробелов: это
  /// делает сервер (`leagues.normalize_invite_code`), и вторая нормализация на
  /// клиенте означала бы два ответа на вопрос «тот же это код или другой».
  Future<League> joinLeague(String code) => callApi(
    () => _api.v1.v1FantasyLeaguesJoinCreate(body: LeagueJoin(code: code)),
  );

  /// Страница таблицы лиги [league] со смещением [offset].
  ///
  /// Смещение, а не курсор, — так отдаёт контракт (`v1_client.dart:98-108`), и
  /// это единственный список в приложении с таким листанием: место в таблице
  /// считается оконной функцией, по которой курсор не строится.
  ///
  /// [phase] сужает таблицу до туров одной фазы рейтинга; `null` — за всю
  /// серию, и это именно отсутствие параметра, а не особое его значение.
  Future<PaginatedLeagueStandingList> fetchStandings(
    int league, {
    required int limit,
    required int offset,
    int? phase,
  }) => callApi(
    () => _api.v1.v1FantasyLeaguesStandingsList(
      league: league,
      limit: limit,
      offset: offset,
      phase: phase,
    ),
  );
}
