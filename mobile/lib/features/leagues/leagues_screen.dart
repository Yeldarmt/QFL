import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/leagues/leagues_providers.dart';
import 'package:qfl/features/leagues/widgets/league_card.dart';
import 'package:qfl/features/leagues/widgets/league_creation_sheet.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// «Мои лиги»: общая, клубная и мини-лиги (§4.4).
///
/// Мини-лиги стоят выше автоматических, хотя сервер отдаёт их последними: в
/// общей лиге место человека почти ничего ему не говорит, а мини-лига — то, за
/// чем он на этот экран и приходит (§2.1 называет её главным механизмом роста и
/// считает по ней метрику продукта).
///
/// Три состояния, и все три — ответ по существу, а не ошибка: аккаунта нет,
/// команды нет, лиги есть. Четвёртое — отказ загрузки — показывает
/// `LoadFailureView`, который отличает офлайн от отказа по правилу.
class LeaguesScreen extends StatelessWidget {
  /// Создаёт экран лиг.
  const LeaguesScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(AppL10n.of(context).navLeagues),
      actions: [
        // Два действия в шапке, а не одно: вступить и создать — разные
        // сценарии одного экрана, и оба нужны, когда мини-лига у человека уже
        // есть (приглашающий блок в списке к этому времени пропадает).
        IconButton(
          onPressed: () => context.push(AppRoutes.leaguesJoin),
          icon: const Icon(Icons.vpn_key_outlined),
          tooltip: AppL10n.of(context).leagueJoinTitle,
        ),
        IconButton(
          onPressed: () => showLeagueCreationSheet(context),
          icon: const Icon(Icons.add),
          tooltip: AppL10n.of(context).leagueCreateTitle,
        ),
      ],
    ),
    // Лиги требуют аккаунта (§4.5), как и фэнтези: заголовок и нижняя
    // навигация остаются, содержимое подменяется приглашением войти.
    body: const AccountGuard(child: _Leagues()),
  );
}

class _Leagues extends ConsumerWidget {
  const _Leagues();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final leagues = ref.watch(myLeaguesProvider);

    return switch (leagues) {
      // Команды нет — лигам не от чего считать место, и сервер отвечает на
      // все три пути 404 `team_not_found`. Для человека это не сбой, а
      // «сначала собери состав».
      AsyncData(value: null) => const _TeamRequiredView(),
      AsyncData(:final value?) => _LeagueList(leagues: value),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(myLeaguesProvider),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

/// Аккаунт есть, команды нет: единственный путь отсюда — собрать её в фэнтези.
///
/// Второй формы заведения команды здесь не заводим (решение kickoff этапа 7):
/// она уже есть на «Моей команде», и второй путь в то же состояние — это то, от
/// чего этап 3 отказался, убрав вторую кнопку входа из профиля.
class _TeamRequiredView extends StatelessWidget {
  const _TeamRequiredView();

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return StatusView(
      icon: Icons.groups_outlined,
      title: l10n.leaguesNeedTeamTitle,
      body: l10n.leaguesNeedTeamBody,
      // `go`, а не `push`: фэнтези — соседний таб, а не экран поверх этого.
      action: FilledButton(
        onPressed: () => context.go(AppRoutes.fantasyTeam),
        child: Text(l10n.leaguesNeedTeamAction),
      ),
    );
  }
}

class _LeagueList extends ConsumerWidget {
  const _LeagueList({required this.leagues});

  final List<League> leagues;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final mini = leagues
        .where((league) => league.kind == LeagueKindEnum.mini)
        .toList();
    final automatic = leagues
        .where((league) => league.kind != LeagueKindEnum.mini)
        .toList();

    return RefreshIndicator(
      onRefresh: ref.read(myLeaguesProvider.notifier).refresh,
      child: leagues.isEmpty
          // Пусто здесь — расхождение с бэкендом, а не состояние продукта:
          // общая лига есть у каждого участника серии. Значит,
          // `setup_fantasy_leagues` по этой серии ещё не отработал, и человеку
          // об этом говорить нечего, кроме «загляните позже».
          ? ScrollableStatus(
              child: StatusView(
                icon: Icons.emoji_events_outlined,
                title: l10n.leaguesEmptyTitle,
                body: l10n.leaguesEmptyBody,
              ),
            )
          : ListView(
              // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
              // `RefreshIndicator` не срабатывает, когда содержимое короче
              // экрана и прокручивать нечего.
              physics: const AlwaysScrollableScrollPhysics(),
              padding: const EdgeInsets.only(bottom: AppSpacing.xl),
              children: [
                SectionTitle(title: l10n.leaguesMiniSection),
                if (mini.isEmpty)
                  const _MiniLeagueInvitation()
                else
                  for (final league in mini) _card(context, league),
                const SizedBox(height: AppSpacing.md),
                SectionTitle(title: l10n.leaguesAutomaticSection),
                for (final league in automatic) _card(context, league),
                if (!automatic.any(
                  (league) => league.kind == LeagueKindEnum.club,
                ))
                  const _NoClubLeagueNote(),
                const _ClubBattleCard(),
              ],
            ),
    );
  }

  Widget _card(BuildContext context, League league) => LeagueCard(
    league: league,
    onTap: () => context.push(AppRoutes.league(league.id)),
  );
}

/// Вход в битву клубов (неделя 12).
///
/// Рядом с клубной лигой, а не вместо неё: лига — таблица болельщиков одного
/// клуба, битва — встреча клубов между собой по календарю КПЛ, и это разные
/// соревнования на одних и тех же людях.
///
/// Показывается и без выбранного клуба: встречи тура и таблица серии на экране
/// есть в любом случае, а звать выбрать клуб он умеет сам.
class _ClubBattleCard extends StatelessWidget {
  const _ClubBattleCard();

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Card(
      margin: leagueCardMargin,
      child: ListTile(
        onTap: () => context.push(AppRoutes.clubBattle),
        leading: const Icon(Icons.shield_outlined),
        title: Text(l10n.clubBattleTitle),
        subtitle: Text(l10n.clubBattleEntryBody),
        trailing: const Icon(Icons.chevron_right),
      ),
    );
  }
}

/// Мини-лиг нет: зовём завести свою или вступить по коду.
///
/// Приглашающий блок, а не пустая секция: доля игроков хотя бы в одной
/// мини-лиге — метрика продукта (§2.1, порог 60 %), и экран, который об этом
/// молчит, оставляет человека в двух автоматических лигах, где место ему ничего
/// не говорит.
class _MiniLeagueInvitation extends StatelessWidget {
  const _MiniLeagueInvitation();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Card(
      margin: leagueCardMargin,
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              l10n.leaguesMiniInvitationTitle,
              style: theme.textTheme.titleSmall,
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(
              l10n.leaguesMiniInvitationBody,
              style: theme.textTheme.bodySmall,
            ),
            const SizedBox(height: AppSpacing.lg),
            FilledButton(
              onPressed: () => showLeagueCreationSheet(context),
              child: Text(l10n.leagueCreateAction),
            ),
            const SizedBox(height: AppSpacing.sm),
            TextButton(
              onPressed: () => context.push(AppRoutes.leaguesJoin),
              child: Text(l10n.leagueJoinAction),
            ),
          ],
        ),
      ),
    );
  }
}

/// Клубной лиги в списке нет — потому что не выбран любимый клуб.
///
/// Объяснение с действием, а не сообщение: клубная лига заводится не кнопкой, а
/// полем в профиле (`user.favorite_team` на стороне сервера), и без ссылки туда
/// человек искал бы её среди лиг, где её никогда не будет.
class _NoClubLeagueNote extends StatelessWidget {
  const _NoClubLeagueNote();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.md,
        AppSpacing.lg,
        0,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            l10n.leaguesNoClubLeague,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          TextButton(
            onPressed: () => context.go(AppRoutes.profile),
            child: Text(l10n.leaguesChooseClubAction),
          ),
        ],
      ),
    );
  }
}
