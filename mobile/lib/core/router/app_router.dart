import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/deeplinks/deep_link.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/router/app_shell.dart';
import 'package:qfl/core/router/route_not_found_screen.dart';
import 'package:qfl/features/auth/sign_in_screen.dart';
import 'package:qfl/features/auth/telegram_auth.dart';
import 'package:qfl/features/catalog/player_screen.dart';
import 'package:qfl/features/catalog/team_screen.dart';
import 'package:qfl/features/fantasy/club_battle_screen.dart';
import 'package:qfl/features/fantasy/fantasy_screen.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_screen.dart';
import 'package:qfl/features/fantasy/home_screen.dart';
import 'package:qfl/features/fantasy/points_screen.dart';
import 'package:qfl/features/fantasy/price_list_screen.dart';
import 'package:qfl/features/fantasy/transfers_screen.dart';
import 'package:qfl/features/leagues/join_league_screen.dart';
import 'package:qfl/features/leagues/league_screen.dart';
import 'package:qfl/features/leagues/leagues_screen.dart';
import 'package:qfl/features/matches/match_screen.dart';
import 'package:qfl/features/matches/matches_screen.dart';
import 'package:qfl/features/profile/glyph_probe_screen.dart';
import 'package:qfl/features/profile/profile_screen.dart';
import 'package:qfl/features/profile/push_settings_screen.dart';
import 'package:qfl/features/standings/standings_screen.dart';

/// Роутер приложения.
///
/// Собирается один раз и не пересоздаётся при смене языка: заголовки берут
/// строки из `AppL10n` в своих `build`, а пересборка роутера сбросила бы
/// открытые экраны.
final routerProvider = Provider<GoRouter>((ref) {
  // `ref.read`, а не `ref.watch`: значение нужно один раз, на старте.
  // Подписка пересоздавала бы роутер при входе и выходе, сбрасывая открытые
  // экраны — то же, от чего оберегает комментарий у самого провайдера.
  //
  // Пришедший диплинк стартовый экран НЕ перебивает: `go_router` берёт
  // `initialLocation` только когда платформа не дала адреса
  // (`_effectiveInitialLocation`), а ссылка его даёт.
  final start = AppRoutes.start(hasSession: ref.read(sessionProvider));

  return GoRouter(
    initialLocation: start,
    redirect: (context, state) {
      // Возврат из Telegram адресом экрана не является: это та же схема
      // `qfl://`, но ведёт она не на экран, а в нативный SDK, которому
      // Android доставил тот же intent. Человека возвращаем на вход — он
      // оттуда и ушёл, и там его ждёт незавершённый запрос токенов.
      if (isTelegramCallback(state.uri)) {
        return AppRoutes.signIn;
      }

      // Ссылка своей схемы приходит целиком, и её надо привести к адресу
      // экрана: у `qfl://leagues/join/ABC` первый сегмент пути съеден
      // authority.
      final target = deepLinkLocation(state.uri);
      if (target != null) {
        return target;
      }

      // Адрес без пути экрана не называет — так выглядит `qfl://` без хвоста,
      // то есть обрезанная в мессенджере ссылка. Открываем приложение как
      // обычно, а не показываем ошибку: ссылка привела, просто не сказала
      // куда.
      //
      // Сессия спрашивается заново, а не берётся из `start` выше: `start`
      // посчитан один раз при сборке роутера, а между запуском и приходом
      // ссылки человек мог войти — и тогда его дом уже фэнтези, а не матчи.
      if (state.uri.path.isEmpty || state.uri.path == '/') {
        return AppRoutes.start(hasSession: ref.read(sessionProvider));
      }

      return null;
    },
    // Схема `qfl://` зарегистрирована без ограничения пути, поэтому приложение
    // открывает любая ссылка этой схемы, а не только приглашение. Без своего
    // экрана неизвестный адрес показал бы отладочную страницу `go_router`.
    errorBuilder: (context, state) => const RouteNotFoundScreen(),
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) =>
            AppShell(navigationShell: navigationShell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.fantasy,
                builder: (context, state) => const FantasyHomeScreen(),
                routes: [
                  GoRoute(
                    // Относительным путём: `go_router` склеит его с
                    // родительским в AppRoutes.fantasyTeam. Состав живёт под
                    // домом, а не наоборот (гейт 1 недели 11, раскладка FPL).
                    path: 'team',
                    builder: (context, state) => const FantasyScreen(),
                  ),
                  GoRoute(
                    // Относительным путём: `go_router` склеит его с
                    // родительским в AppRoutes.fantasyPoints.
                    path: 'points',
                    builder: (context, state) => const PointsScreen(),
                    routes: [
                      GoRoute(
                        // Чужая расшифровка: сюда ведёт стрелка «максимум» с
                        // дома. Объявлена подроутом очков, а не вторым
                        // экраном, — это тот же `PointsScreen` с командой
                        // параметром, как и у лиг.
                        path: ':team',
                        builder: (context, state) =>
                            PointsScreen(team: _idOf(state, 'team')),
                      ),
                    ],
                  ),
                  GoRoute(
                    // Относительным путём, как и очки: `go_router` склеит его
                    // с родительским в AppRoutes.fantasyTransfers.
                    path: 'transfers',
                    builder: (context, state) => const TransfersScreen(),
                  ),
                  GoRoute(
                    // Относительным путём: `go_router` склеит его с
                    // родительским в AppRoutes.fantasyFixtures.
                    path: 'fixtures',
                    builder: (context, state) =>
                        const FixtureDifficultyScreen(),
                  ),
                  GoRoute(
                    // Относительным путём: `go_router` склеит его с
                    // родительским в AppRoutes.fantasyPriceList.
                    path: 'price-list',
                    builder: (context, state) => const PriceListScreen(),
                  ),
                ],
              ),
            ],
          ),
          _branch(AppRoutes.matches, const MatchesScreen()),
          _branch(AppRoutes.standings, const StandingsScreen()),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.leagues,
                builder: (context, state) => const LeaguesScreen(),
                routes: [
                  GoRoute(
                    // Относительным путём: `go_router` склеит его с
                    // родительским в AppRoutes.clubBattle. Объявлена, как и
                    // «join», РАНЬШЕ шаблона `:id` — иначе «club-battle»
                    // прочиталось бы идентификатором лиги.
                    path: 'club-battle',
                    builder: (context, state) => const ClubBattleScreen(),
                  ),
                  GoRoute(
                    // Вступление объявлено РАНЬШЕ шаблона с идентификатором:
                    // `go_router` разбирает подроуты по порядку, и «join»
                    // иначе попал бы в `:id` — то есть ссылка-приглашение
                    // открывала бы таблицу несуществующей лиги.
                    path: 'join',
                    builder: (context, state) => const JoinLeagueScreen(),
                  ),
                  GoRoute(
                    // Адрес ссылки-приглашения (§4.4). Отдельным роутом, а не
                    // подроутом `join`: код подставляется в ту же форму, а
                    // вложенность положила бы её экраном поверх пустой формы.
                    //
                    // Код не проверяется здесь ничем: длину и алфавит знает
                    // сервер (§11 — валидация на бэкенде), и битый код обязан
                    // доехать до формы, чтобы она показала отказ, а не
                    // упереться в несовпадение роута.
                    path: 'join/:code',
                    builder: (context, state) =>
                        JoinLeagueScreen(code: state.pathParameters['code']),
                  ),
                  GoRoute(
                    // Относительными путями: `go_router` склеит их с
                    // родительским в AppRoutes.league/leagueTeamPoints.
                    path: ':id',
                    builder: (context, state) =>
                        LeagueScreen(leagueId: _idOf(state, 'id')),
                    routes: [
                      GoRoute(
                        path: 'points/:team',
                        // Тот же экран очков, что и у своей команды, — с чужой
                        // командой параметром (§4.3). Второго экрана для того
                        // же не заводим: этап 6 оставил параметр под лиги.
                        builder: (context, state) =>
                            PointsScreen(team: _idOf(state, 'team')),
                      ),
                    ],
                  ),
                ],
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.profile,
                builder: (context, state) => const ProfileScreen(),
                routes: [
                  GoRoute(
                    // Вложенный путь пишется относительным: `go_router`
                    // склеит его с родительским в AppRoutes.pushSettings.
                    path: 'push',
                    builder: (context, state) => const PushSettingsScreen(),
                  ),
                  GoRoute(
                    // Вложенный путь пишется относительным: `go_router`
                    // склеит его с родительским в AppRoutes.glyphProbe.
                    path: 'glyphs',
                    builder: (context, state) => const GlyphProbeScreen(),
                  ),
                ],
              ),
            ],
          ),
        ],
      ),
      GoRoute(
        // Вход живёт поверх оболочки, а не в табе: его открывает любой экран,
        // потребовавший аккаунт, и возврат должен вести обратно туда же.
        path: AppRoutes.signIn,
        builder: (context, state) => const SignInScreen(),
      ),
      GoRoute(
        path: AppRoutes.teamPattern,
        builder: (context, state) => TeamScreen(
          // Нечисловой идентификатор — это битая ссылка (диплинк из пуша или
          // ручной ввод), а не сбой: показываем экран клуба, которого нет,
          // вместо падения роутера.
          teamId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
        ),
      ),
      GoRoute(
        // Путь длиннее ветки нижней навигации (`/matches`), поэтому экран
        // матча открывается поверх оболочки, а не внутри вкладки: `go_router`
        // выбирает точное совпадение, и `/matches` остаётся за вкладкой.
        path: AppRoutes.matchPattern,
        builder: (context, state) => MatchScreen(
          matchId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
        ),
      ),
      GoRoute(
        path: AppRoutes.playerPattern,
        builder: (context, state) => PlayerScreen(
          playerId: int.tryParse(state.pathParameters['id'] ?? '') ?? 0,
        ),
      ),
    ],
  );
});

/// Числовой параметр пути или `0`, если он не число.
///
/// Нечисловой идентификатор — это битая ссылка (диплинк, ручной ввод), а не
/// сбой: экран покажет, что такой лиги или команды нет, вместо падения роутера.
/// Тот же приём, что у клуба, матча и игрока.
int _idOf(GoRouterState state, String name) =>
    int.tryParse(state.pathParameters[name] ?? '') ?? 0;

/// Ветка нижней навигации из одного экрана.
StatefulShellBranch _branch(String path, Widget screen) => StatefulShellBranch(
  routes: [GoRoute(path: path, builder: (context, state) => screen)],
);
