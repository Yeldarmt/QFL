// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:dio/dio.dart';
import 'package:retrofit/retrofit.dart';

import '../models/config.dart';
import '../models/fantasy_series.dart';
import '../models/match_detail.dart';
import '../models/match_list.dart';
import '../models/paginated_match_list_list.dart';
import '../models/paginated_player_list.dart';
import '../models/player.dart';
import '../models/player_with_season_stats.dart';
import '../models/round.dart';
import '../models/standing.dart';
import '../models/status.dart';
import '../models/team.dart';

part 'v1_client.g.dart';

@RestApi()
abstract class V1Client {
  factory V1Client(Dio dio, {String? baseUrl}) = _V1Client;

  @GET('/api/v1/config/')
  Future<Config> v1ConfigRetrieve();

  /// Серия, в которую играют сейчас (§6.3).
  @GET('/api/v1/fantasy/series/current/')
  Future<FantasySeries> v1FantasySeriesCurrentRetrieve();

  /// [cursor] - Нәтижелерді беттеуге арналған курсор мәні.
  ///
  /// [round] - Номер тура.
  ///
  /// [season] - Сезон, по умолчанию текущий.
  ///
  /// [status] - Статус матча.
  ///
  /// [team] - Клуб (домашний или гостевой).
  @GET('/api/v1/matches/')
  Future<PaginatedMatchListList> v1MatchesList({
    @Query('cursor') String? cursor,
    @Query('round') int? round,
    @Query('season') int? season,
    @Query('status') Status? status,
    @Query('team') int? team,
  });

  /// [id] - матч нысанын анықтайтын бірегей бүтін сан мәні.
  @GET('/api/v1/matches/{id}/')
  Future<MatchDetail> v1MatchesRetrieve({
    @Path('id') required int id,
  });

  /// Идущие матчи (§2.1: закреплены сверху). Кеш 10 секунд по §6.3.
  @GET('/api/v1/matches/live/')
  Future<List<MatchList>> v1MatchesLiveList();

  /// Список туров (§2.1: по умолчанию текущий). Логика — в `services.py` (§11).
  ///
  /// [season] - Сезон, по умолчанию текущий.
  @GET('/api/v1/matches/rounds/')
  Future<List<Round>> v1MatchesRoundsList({
    @Query('season') int? season,
  });

  /// [cursor] - Нәтижелерді беттеуге арналған курсор мәні.
  @GET('/api/v1/players/')
  Future<PaginatedPlayerList> v1PlayersList({
    @Query('cursor') String? cursor,
  });

  /// [id] - игрок нысанын анықтайтын бірегей бүтін сан мәні.
  @GET('/api/v1/players/{id}/')
  Future<PlayerWithSeasonStats> v1PlayersRetrieve({
    @Path('id') required int id,
  });

  /// [season] - Сезон, по умолчанию текущий
  @GET('/api/v1/standings/')
  Future<List<Standing>> v1StandingsList({
    @Query('season') int? season,
  });

  /// [id] - строка таблицы нысанын анықтайтын бірегей бүтін сан мәні.
  @GET('/api/v1/standings/{id}/')
  Future<Standing> v1StandingsRetrieve({
    @Path('id') required int id,
  });

  @GET('/api/v1/teams/')
  Future<List<Team>> v1TeamsList();

  /// [id] - клуб нысанын анықтайтын бірегей бүтін сан мәні.
  @GET('/api/v1/teams/{id}/')
  Future<Team> v1TeamsRetrieve({
    @Path('id') required int id,
  });

  /// Состав клуба (§2.3).
  ///
  /// [id] - клуб нысанын анықтайтын бірегей бүтін сан мәні.
  @GET('/api/v1/teams/{id}/squad/')
  Future<List<Player>> v1TeamsSquadList({
    @Path('id') required int id,
  });
}
