// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:dio/dio.dart';
import 'package:retrofit/retrofit.dart';

import '../models/apple_sign_in.dart';
import '../models/config.dart';
import '../models/fantasy_series.dart';
import '../models/match_detail.dart';
import '../models/match_list.dart';
import '../models/me.dart';
import '../models/paginated_match_list_list.dart';
import '../models/paginated_player_list.dart';
import '../models/patched_me.dart';
import '../models/phone_code_request.dart';
import '../models/phone_code_verify.dart';
import '../models/player.dart';
import '../models/player_with_season_stats.dart';
import '../models/round.dart';
import '../models/standing.dart';
import '../models/status.dart';
import '../models/team.dart';
import '../models/token_pair.dart';
import '../models/token_refresh_request.dart';

part 'v1_client.g.dart';

@RestApi()
abstract class V1Client {
  factory V1Client(Dio dio, {String? baseUrl}) = _V1Client;

  /// Вход через Apple Sign In (§4.5).
  @POST('/api/v1/auth/apple/')
  Future<TokenPair> v1AuthAppleCreate({
    @Body() required AppleSignIn body,
  });

  /// Запрос кода подтверждения на телефон (§4.5).
  @POST('/api/v1/auth/phone/request-code/')
  Future<void> v1AuthPhoneRequestCodeCreate({
    @Body() required PhoneCodeRequest body,
  });

  /// Проверка кода: аккаунт заводится или находится, выдаётся пара токенов.
  @POST('/api/v1/auth/phone/verify/')
  Future<TokenPair> v1AuthPhoneVerifyCreate({
    @Body() required PhoneCodeVerify body,
  });

  /// Обновление пары по `refresh`-токену.
  ///
  /// Берётся у `simplejwt`, а не пишется своя: разбор и проверка подписи токена — та же.
  /// библиотека, что их выдала. Обёртка нужна только контракту: ответ описывается той же.
  /// моделью `TokenPair`, что и вход, иначе Dart-клиент получил бы под обновление токенов.
  /// вторую структуру с теми же двумя полями.
  @POST('/api/v1/auth/refresh/')
  Future<TokenPair> v1AuthRefreshCreate({
    @Body() required TokenRefreshRequest body,
  });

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

  /// Свой профиль: имя, любимый клуб, язык (§4.5).
  ///
  /// `IsAuthenticated` выписан явно, хотя иначе и не работает: глобальный дефолт API —.
  /// `AllowAny` (справочная часть открыта, §4.5), и молчаливое наследование на пути, который.
  /// отдаёт личные данные, читалось бы как забытое разрешение. Ровно этот дефолт назван риском.
  /// в карте фичи (R8).
  @GET('/api/v1/me/')
  Future<Me> v1MeRetrieve();

  /// Свой профиль: имя, любимый клуб, язык (§4.5).
  ///
  /// `IsAuthenticated` выписан явно, хотя иначе и не работает: глобальный дефолт API —.
  /// `AllowAny` (справочная часть открыта, §4.5), и молчаливое наследование на пути, который.
  /// отдаёт личные данные, читалось бы как забытое разрешение. Ровно этот дефолт назван риском.
  /// в карте фичи (R8).
  @PATCH('/api/v1/me/')
  Future<Me> v1MePartialUpdate({
    @Body() PatchedMe? body,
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
