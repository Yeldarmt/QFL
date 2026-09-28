import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/leagues/data/league_table.dart';
import 'package:qfl/features/leagues/data/league_title.dart';
import 'package:qfl/features/leagues/leagues_providers.dart';
import 'package:qfl/features/leagues/widgets/league_standings_table.dart';
import 'package:qfl/features/leagues/widgets/phase_switch.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// За сколько точек до конца списка просить следующую страницу.
///
/// Полтора экрана телефона: страница успевает приехать, пока человек доводит
/// прокрутку до конца, и он не видит ни спиннера, ни рывка.
const _prefetchExtent = 600.0;

/// Таблица одной лиги (§4.4): место, изменение за тур, очки за тур, всего.
///
/// Заголовок берётся из уже загруженного списка лиг, а не спрашивается вторым
/// запросом: экран открывают из этого списка, и подпись лиги там уже есть.
/// Открытый по ссылке (этап 8) экран останется без имени в заголовке — тогда
/// показывается общая подпись «Лига», а не пустота.
class LeagueScreen extends ConsumerStatefulWidget {
  /// Создаёт экран таблицы лиги [leagueId].
  const LeagueScreen({required this.leagueId, super.key});

  /// Лига, чью таблицу показываем.
  final int leagueId;

  @override
  ConsumerState<LeagueScreen> createState() => _LeagueScreenState();
}

class _LeagueScreenState extends ConsumerState<LeagueScreen> {
  final _controller = ScrollController();

  /// Выбранная фаза рейтинга; `null` — таблица за всю серию.
  ///
  /// Экран всегда открывается на «за всю серию» и выбор между заходами не
  /// помнит: фаза — это взгляд на таблицу, а не настройка, и запомненная
  /// сентябрьская фаза встречала бы человека в декабре таблицей, которая
  /// перестала меняться.
  int? _phase;

  /// Что сейчас показывает экран.
  LeagueTableQuery get _query => (league: widget.leagueId, phase: _phase);

  @override
  void initState() {
    super.initState();
    _controller.addListener(_onScroll);
  }

  @override
  void dispose() {
    _controller
      ..removeListener(_onScroll)
      ..dispose();
    super.dispose();
  }

  /// Прокрутка подошла к концу — просим следующую страницу.
  ///
  /// Повторные вызовы безобидны: на одном жесте слушатель срабатывает десятки
  /// раз, а `loadMore` не делает ничего, пока страница в полёте или пока
  /// нечего дочитывать.
  void _onScroll() {
    if (!_controller.hasClients) return;
    if (_controller.position.extentAfter > _prefetchExtent) return;
    unawaited(
      ref.read(leagueTableProvider(_query).notifier).loadMore(),
    );
  }

  /// Дочитать страницу, если загруженное не заполнило экран.
  ///
  /// Без этой проверки таблица на планшете обрывалась бы на первой странице
  /// навсегда: прокручивать нечего, события прокрутки не приходят, и второй
  /// страницы никто не просит. Проверяется после кадра — до него у
  /// контроллера нет ни размеров, ни позиции.
  void _prefetchIfShort() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) _onScroll();
    });
  }

  /// Показать таблицу фазы [phase] (`null` — за всю серию).
  ///
  /// Прокрутка сбрасывается наверх: у каждой фазы своё состояние листания, и
  /// контроллер, оставшийся на позиции прежней таблицы, показал бы новую с
  /// середины — а начинается она с первого места.
  void _selectPhase(int? phase) {
    setState(() => _phase = phase);
    if (_controller.hasClients) _controller.jumpTo(0);
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final table = ref.watch(leagueTableProvider(_query));
    final league = ref
        .watch(myLeaguesProvider)
        .value
        ?.where((row) => row.id == widget.leagueId)
        .firstOrNull;
    // Фазы едут вместе с серией, которая уже загружена и закеширована: своего
    // запроса переключателю не нужно. Серия ещё не пришла или фаз у неё нет —
    // переключателя нет вовсе, и экран выглядит ровно как до недели 12.
    final phases = ref.watch(fantasySeriesProvider).value?.value.phases ?? [];

    // Страница пришла, а дочитывать ещё есть что: если экран ею не заполнен,
    // прокрутки не будет вовсе — значит просим следующую сами.
    if (table.value?.hasMore ?? false) _prefetchIfShort();

    return Scaffold(
      appBar: AppBar(
        title: Text(league?.title(l10n) ?? l10n.leagueTitleFallback),
      ),
      // Гейт аккаунта нужен и здесь, хотя экран открывают из списка лиг,
      // который уже за гейтом: на него ведёт вложенный адрес `/leagues/:id`,
      // то есть попасть можно ссылкой снаружи и на web прямым адресом. Без
      // гейта таблица приватной мини-лиги показалась бы вышедшему из аккаунта.
      body: AccountGuard(
        child: Column(
          children: [
            if (phases.isNotEmpty)
              PhaseSwitch(
                phases: phases,
                selected: _phase,
                onSelected: _selectPhase,
              ),
            Expanded(
              child: switch (table) {
                AsyncData(:final value) => _Table(
                  query: _query,
                  table: value,
                  controller: _controller,
                ),
                AsyncError(:final error) => LoadFailureView(
                  error: error,
                  onRetry: () => ref.invalidate(leagueTableProvider(_query)),
                ),
                _ => const Center(child: CircularProgressIndicator()),
              },
            ),
          ],
        ),
      ),
    );
  }
}

class _Table extends ConsumerWidget {
  const _Table({
    required this.query,
    required this.table,
    required this.controller,
  });

  final LeagueTableQuery query;
  final LeagueTable table;
  final ScrollController controller;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);

    return RefreshIndicator(
      onRefresh: ref.read(leagueTableProvider(query).notifier).refresh,
      child: table.rows.isEmpty
          ? ScrollableStatus(
              controller: controller,
              child: StatusView(
                icon: Icons.leaderboard_outlined,
                title: l10n.leagueTableEmptyTitle,
                body: l10n.leagueTableEmptyBody,
              ),
            )
          : LeagueStandingsTable(
              rows: table.rows,
              controller: controller,
              // Строка ведёт в расшифровку очков этой команды: этап 6 оставил
              // под это параметр `team` у экрана очков. Открывается последний
              // сыгранный тур, поэтому отказ `squad_hidden` («чужой состав до
              // дедлайна») здесь не наступает.
              onTeamTap: (teamId) => context.push(
                AppRoutes.leagueTeamPoints(query.league, teamId),
              ),
              // Индикатор — только пока страница в полёте. Постоянный
              // спиннер под последней строкой обещал бы загрузку, которой в
              // этот момент нет: следующую страницу просит прокрутка.
              footer: table.isLoadingMore
                  ? const Padding(
                      padding: EdgeInsets.all(AppSpacing.lg),
                      child: Center(child: CircularProgressIndicator()),
                    )
                  : null,
            ),
    );
  }
}
