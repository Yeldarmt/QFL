// coverage:ignore-file
// GENERATED CODE - DO NOT MODIFY BY HAND
// ignore_for_file: type=lint, unused_import, invalid_annotation_target, unnecessary_import

import 'package:dio/dio.dart';
import 'package:retrofit/retrofit.dart';

import '../models/apple_sign_in.dart';
import '../models/chip.dart';
import '../models/club_battle_row.dart';
import '../models/config.dart';
import '../models/device.dart';
import '../models/device_registration.dart';
import '../models/device_token.dart';
import '../models/fantasy_series.dart';
import '../models/league.dart';
import '../models/league_create.dart';
import '../models/league_join.dart';
import '../models/match_detail.dart';
import '../models/match_list.dart';
import '../models/me.dart';
import '../models/my_team.dart';
import '../models/paginated_league_standing_list.dart';
import '../models/paginated_match_list_list.dart';
import '../models/paginated_player_list.dart';
import '../models/patched_me.dart';
import '../models/patched_team_profile.dart';
import '../models/phone_code_request.dart';
import '../models/phone_code_verify.dart';
import '../models/player.dart';
import '../models/player_price.dart';
import '../models/player_with_season_stats.dart';
import '../models/position.dart';
import '../models/round.dart';
import '../models/round_club_battle.dart';
import '../models/round_points.dart';
import '../models/round_summary.dart';
import '../models/sort.dart';
import '../models/squad_updated.dart';
import '../models/squad_write.dart';
import '../models/standing.dart';
import '../models/status.dart';
import '../models/team.dart';
import '../models/team_name.dart';
import '../models/telegram_sign_in.dart';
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

  /// Вход через Telegram Login (§4.5, механика недели 12).
  @POST('/api/v1/auth/telegram/')
  Future<TokenPair> v1AuthTelegramCreate({
    @Body() required TelegramSignIn body,
  });

  @GET('/api/v1/config/')
  Future<Config> v1ConfigRetrieve();

  /// Регистрация и обновление устройства (§2.4, §6.4).
  ///
  /// `AllowAny` выписан явно, хотя таков и глобальный дефолт: справочные пуши работают без.
  /// аккаунта (§4.5), и на пути, который принимает push-токен, молчаливое наследование читалось.
  /// бы как забытый `IsAuthenticated`. Кто пришёл — видно по токену доступа: он же решает,.
  /// привязать устройство к аккаунту или оставить ничьим.
  ///
  /// Один `POST` и на создание, и на обновление: приложение шлёт токен при каждом старте и не.
  /// обязано помнить, регистрировало ли оно его раньше. Идемпотентность — по `push_token`.
  @POST('/api/v1/devices/')
  Future<Device> v1DevicesCreate({
    @Body() required DeviceRegistration body,
  });

  /// Отвязка устройства от аккаунта при выходе (§4.5).
  ///
  /// Своим путём, а не полем в теле регистрации: отвязка требует аутентификации — иначе её мог бы.
  /// выполнить всякий, кто знает токен, — а регистрация обязана работать и без неё.
  ///
  /// Устройство остаётся активным: справочные пуши после выхода из аккаунта продолжают.
  /// приходить (§2.4). Гаснут только те, которые адресуются человеку.
  @POST('/api/v1/devices/detach/')
  Future<Device> v1DevicesDetachCreate({
    @Body() required DeviceToken body,
  });

  /// Таблица битвы клубов за серию — очки 3-1-0 (неделя 12, `PROPOSALS.md` §1).
  ///
  /// Не листается, в отличие от таблицы лиги: строк здесь столько, сколько клубов в сезоне —.
  /// шестнадцать, — и курсорная пагинация стоила бы клиенту второй ветки разбора ответа ради.
  /// страниц, которых не бывает (тот же приём, что у прайс-листа серии и списка лиг).
  @GET('/api/v1/fantasy/club-battle/standings/')
  Future<List<ClubBattleRow>> v1FantasyClubBattleStandingsList();

  /// Мои лиги и создание мини-лиги (§6.3).
  ///
  /// Список не листается: лиг у человека единицы — общая, клубная и те мини-лиги, коды.
  /// которых ему прислали. Курсорная пагинация здесь стоила бы клиенту второй ветки разбора.
  /// ответа ради страниц, которых не бывает (тот же приём, что у прайс-листа серии).
  @GET('/api/v1/fantasy/leagues/')
  Future<List<League>> v1FantasyLeaguesList();

  /// Мои лиги и создание мини-лиги (§6.3).
  ///
  /// Список не листается: лиг у человека единицы — общая, клубная и те мини-лиги, коды.
  /// которых ему прислали. Курсорная пагинация здесь стоила бы клиенту второй ветки разбора.
  /// ответа ради страниц, которых не бывает (тот же приём, что у прайс-листа серии).
  @POST('/api/v1/fantasy/leagues/')
  Future<League> v1FantasyLeaguesCreate({
    @Body() required LeagueCreate body,
  });

  /// Таблица лиги (§4.4, §6.3): место, изменение за тур, очки за тур, всего.
  ///
  /// [limit] - Әр бетте қайтарылатын нәтиже саны.
  ///
  /// [offset] - Нәтижелер қайтарылатын бастапқы индекс.
  ///
  /// [phase] - Фаза рейтинга; без параметра — за всю серию.
  @GET('/api/v1/fantasy/leagues/{league}/standings/')
  Future<PaginatedLeagueStandingList> v1FantasyLeaguesStandingsList({
    @Path('league') required int league,
    @Query('limit') int? limit,
    @Query('offset') int? offset,
    @Query('phase') int? phase,
  });

  /// Вступление в мини-лигу по коду приглашения (§6.3).
  @POST('/api/v1/fantasy/leagues/join/')
  Future<League> v1FantasyLeaguesJoinCreate({
    @Body() required LeagueJoin body,
  });

  /// Моя команда в текущей серии: чтение, создание, правка имени и эмблемы (§6.3).
  ///
  /// Создание отдельным методом, а не побочным эффектом первой записи состава (решение.
  /// kickoff этапа 4): §6.3 такого пути не называет, но без него команду не заводит никто —.
  /// `GET` отдавал бы 404 всем живым пользователям.
  @GET('/api/v1/fantasy/my-team/')
  Future<MyTeam> v1FantasyMyTeamRetrieve();

  /// Моя команда в текущей серии: чтение, создание, правка имени и эмблемы (§6.3).
  ///
  /// Создание отдельным методом, а не побочным эффектом первой записи состава (решение.
  /// kickoff этапа 4): §6.3 такого пути не называет, но без него команду не заводит никто —.
  /// `GET` отдавал бы 404 всем живым пользователям.
  @POST('/api/v1/fantasy/my-team/')
  Future<MyTeam> v1FantasyMyTeamCreate({
    @Body() required TeamName body,
  });

  /// Моя команда в текущей серии: чтение, создание, правка имени и эмблемы (§6.3).
  ///
  /// Создание отдельным методом, а не побочным эффектом первой записи состава (решение.
  /// kickoff этапа 4): §6.3 такого пути не называет, но без него команду не заводит никто —.
  /// `GET` отдавал бы 404 всем живым пользователям.
  @PATCH('/api/v1/fantasy/my-team/')
  Future<MyTeam> v1FantasyMyTeamPartialUpdate({
    @Body() PatchedTeamProfile? body,
  });

  /// Фишка открытого тура: включить (`POST`) и снять (`DELETE`) до дедлайна (§4.1).
  ///
  /// Снятие — своим методом, а не `chip: null` в теле: необязательное поле в теле запроса.
  /// дало бы в Dart-клиенте nullable-тип там, где значение обязательно.
  @POST('/api/v1/fantasy/my-team/chip/')
  Future<MyTeam> v1FantasyMyTeamChipCreate({
    @Body() required Chip body,
  });

  /// Фишка открытого тура: включить (`POST`) и снять (`DELETE`) до дедлайна (§4.1).
  ///
  /// Снятие — своим методом, а не `chip: null` в теле: необязательное поле в теле запроса.
  /// дало бы в Dart-клиенте nullable-тип там, где значение обязательно.
  @DELETE('/api/v1/fantasy/my-team/chip/')
  Future<MyTeam> v1FantasyMyTeamChipDestroy();

  /// Запись состава на открытый тур (§6.3).
  ///
  /// `PUT`, а не `POST`: состав тура — одна сущность, которую правка заменяет целиком, и.
  /// повторная отправка того же тела обязана не менять ничего (`record_transfers` на это.
  /// и рассчитан).
  @PUT('/api/v1/fantasy/my-team/squad/')
  Future<SquadUpdated> v1FantasyMyTeamSquadUpdate({
    @Body() required SquadWrite body,
  });

  /// Прайс-лист серии: кого можно купить и за сколько (§6.3).
  ///
  /// [maxPrice] - Цена не выше указанной.
  ///
  /// [position] - Позиция в серии.
  ///
  /// [sort] - Порядок: по цене, по фамилии на языке запроса, по очкам за серию, по форме или по владению. Игроки, у которых поля порядка нет, идут в хвост в обе стороны: пустое поле — не «худшее» значение, а отсутствие сведений.
  ///
  /// [team] - Клуб, замороженный серией.
  @GET('/api/v1/fantasy/players/')
  Future<List<PlayerPrice>> v1FantasyPlayersList({
    @Query('max_price') double? maxPrice,
    @Query('position') Position? position,
    @Query('sort') Sort? sort,
    @Query('team') int? team,
  });

  /// Встречи клубов в туре: кто с кем и с каким средним баллом.
  ///
  /// Механики нет в ТЗ — она спроектирована и утверждена заказчиком на неделе 12.
  /// (`PROPOSALS.md` §1), поэтому пункта спецификации у этой точки нет.
  ///
  /// Тур спрашивается номером, как и всюду в фэнтези: номер — то, что видит пользователь, и.
  /// внутри серии он однозначен.
  ///
  /// Своя команда не требуется, как и в сводке тура: битва клубов — публичное знание серии, и.
  /// человеку, открывшему экран до сбора состава, она отвечает встречами и пустым `my_club`.
  /// Поэтому команда ищется, а не спрашивается через `own_team`, который её отсутствие считает.
  /// отказом.
  @GET('/api/v1/fantasy/rounds/{round}/club-battle/')
  Future<RoundClubBattle> v1FantasyRoundsClubBattleRetrieve({
    @Path('round') required int round,
  });

  /// Расшифровка очков команды за тур (§4.3, §6.3).
  ///
  /// Тур спрашивается номером в серии команды, а не идентификатором строки: номер — то, что.
  /// видит пользователь, и он однозначен внутри серии (`FantasyRound` уникален по паре).
  ///
  /// Чужая расшифровка отдаётся только после дедлайна тура (инвариант входа 9): до него.
  /// чужой состав — это подсказка, которой §4.1 не предполагает, и получить её чтением было.
  /// бы так же выгодно, как правкой.
  ///
  /// [team] - Чужая команда; по умолчанию своя. Чужая доступна только после дедлайна.
  @GET('/api/v1/fantasy/rounds/{round}/points/')
  Future<RoundPoints> v1FantasyRoundsPointsRetrieve({
    @Path('round') required int round,
    @Query('team') int? team,
  });

  /// Сводка тура: среднее и максимум очков по серии рядом со своим итогом (§6.3).
  ///
  /// Отдельным путём, а не полями в расшифровке: дом фэнтези спрашивает три числа, а.
  /// расшифровка везёт состав, все начисления тура и его матчи — на слабой сети (§3.2) это.
  /// был бы ответ в десятки раз тяжелее показанного.
  ///
  /// Своя команда здесь не требуется: сводка серии — то же публичное знание, что и таблица.
  /// общей лиги, и человеку, открывшему дом до сбора состава, она отвечает числами серии и.
  /// пустым `my_total`. Поэтому команда ищется, а не спрашивается через `own_team`, который.
  /// её отсутствие считает отказом.
  @GET('/api/v1/fantasy/rounds/{round}/summary/')
  Future<RoundSummary> v1FantasyRoundsSummaryRetrieve({
    @Path('round') required int round,
  });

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
