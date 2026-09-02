import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/router/app_shell.dart';
import 'package:qfl/features/auth/sign_in_screen.dart';
import 'package:qfl/features/catalog/player_screen.dart';
import 'package:qfl/features/catalog/team_screen.dart';
import 'package:qfl/features/fantasy/fantasy_screen.dart';
import 'package:qfl/features/fantasy/points_screen.dart';
import 'package:qfl/features/leagues/join_league_screen.dart';
import 'package:qfl/features/leagues/league_screen.dart';
import 'package:qfl/features/leagues/leagues_screen.dart';
import 'package:qfl/features/matches/match_screen.dart';
import 'package:qfl/features/matches/matches_screen.dart';
import 'package:qfl/features/profile/glyph_probe_screen.dart';
import 'package:qfl/features/profile/profile_screen.dart';
import 'package:qfl/features/standings/standings_screen.dart';

/// Роутер приложения.
///
/// Собирается один раз и не пересоздаётся при смене языка: заголовки берут
/// строки из `AppL10n` в своих `build`, а пересборка роутера сбросила бы
/// открытые экраны.
final routerProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    // Фэнтези — первый таб (§8), но стартовый экран недели 3 — «Матчи»:
    // до недели 6 в фэнтези заглушка, и открывать приложение в неё значит
    // показывать «раздел в разработке» вместо содержимого.
    initialLocation: AppRoutes.matches,
    routes: [
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) =>
            AppShell(navigationShell: navigationShell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: AppRoutes.fantasy,
                builder: (context, state) => const FantasyScreen(),
                routes: [
                  GoRoute(
                    // Относительным путём: `go_router` склеит его с
                    // родительским в AppRoutes.fantasyPoints.
                    path: 'points',
                    builder: (context, state) => const PointsScreen(),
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
                    // Вступление объявлено РАНЬШЕ шаблона с идентификатором:
                    // `go_router` разбирает подроуты по порядку, и «join»
                    // иначе попал бы в `:id` — то есть ссылка-приглашение
                    // этапа 8 открывала бы таблицу несуществующей лиги.
                    path: 'join',
                    builder: (context, state) => const JoinLeagueScreen(),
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
