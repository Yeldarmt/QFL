import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/notice_card.dart';
import 'package:qfl/core/widgets/round_strip.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/fantasy/club_battle_providers.dart';
import 'package:qfl/features/fantasy/data/club_battle.dart';
import 'package:qfl/features/fantasy/data/round_choice.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/widgets/club_battle_table.dart';
import 'package:qfl/features/fantasy/widgets/club_meeting_card.dart';
import 'package:qfl/features/fantasy/widgets/club_meeting_row.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Битва клубов: встреча своего клуба в туре и таблица серии (неделя 12).
///
/// Клуб играет с клубом по НАСТОЯЩЕМУ календарю КПЛ, а очки клуба за тур —
/// средний балл его болельщиков (`PROPOSALS.md` §1). Поэтому с каждой встречи
/// есть переход в сам матч: это одна и та же игра, и человек, увидевший пару,
/// первым делом хочет посмотреть её счёт.
///
/// Тур выбирается тем же `roundToShow`, что и на доме фэнтези и на экране
/// очков: после дедлайна текущим туром становится следующий, ещё не сыгранный,
/// и экран встречал бы человека прочерками ровно в те дни, когда он пришёл за
/// результатом (решение kickoff этапа 3 недели 12). Живой тур остаётся в ленте
/// одним касанием.
class ClubBattleScreen extends ConsumerStatefulWidget {
  /// Создаёт экран битвы клубов.
  const ClubBattleScreen({super.key});

  @override
  ConsumerState<ClubBattleScreen> createState() => _ClubBattleScreenState();
}

class _ClubBattleScreenState extends ConsumerState<ClubBattleScreen> {
  /// Выбранный тур; `null` — не выбирали, действует тур по умолчанию.
  ///
  /// Пустое состояние до первого выбора важно по той же причине, что и на
  /// экране очков: серия приезжает асинхронно, и тур по умолчанию известен
  /// только после неё.
  int? _selected;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final series = ref.watch(fantasySeriesProvider);

    return Scaffold(
      appBar: AppBar(title: Text(l10n.clubBattleTitle)),
      // Битва требует аккаунта, как и остальное фэнтези (§4.5): без него
      // сервер не знает, чей клуб подсвечивать.
      body: AccountGuard(
        child: switch (series) {
          AsyncData(:final value) => _rounds(value.value.rounds, l10n),
          AsyncError(:final error) => LoadFailureView(
            error: error,
            onRetry: () => ref.invalidate(fantasySeriesProvider),
          ),
          _ => const Center(child: CircularProgressIndicator()),
        },
      ),
    );
  }

  Widget _rounds(List<FantasyRoundShort> rounds, AppL10n l10n) {
    if (rounds.isEmpty) {
      return StatusView(
        icon: Icons.event_busy_outlined,
        title: l10n.fantasyNoRoundTitle,
        body: l10n.fantasyNoRoundBody,
      );
    }

    final selected =
        _selected ?? roundToShow(rounds, ref.watch(clockProvider)())!.round;
    // Подписка на живой опрос: провайдер сам решает, тикать ли, — тикает
    // только в идущем туре и только пока экран открыт.
    ref.watch(liveClubBattleProvider(selected));

    return Column(
      children: [
        RoundStrip(
          rounds: [for (final round in rounds) round.round],
          selected: selected,
          onSelected: (round) => setState(() => _selected = round),
        ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: () => _refresh(selected),
            child: _Round(round: selected),
          ),
        ),
      ],
    );
  }

  /// Перечитывает обе точки сразу.
  ///
  /// Встречи тура и таблица серии считаются от одних и тех же итогов, и
  /// обновить одну — значит показать рядом два числа из разных моментов.
  Future<void> _refresh(int round) async {
    await (
      ref.read(roundClubBattleProvider(round).notifier).refresh(),
      ref.read(clubBattleStandingsProvider.notifier).refresh(),
    ).wait;
  }
}

/// Встречи одного тура и таблица серии под ними.
class _Round extends ConsumerWidget {
  const _Round({required this.round});

  final int round;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final battle = ref.watch(roundClubBattleProvider(round));
    final clubs = ref.watch(teamsProvider);

    // Справочник клубов — такое же условие показа, как и сам ответ битвы:
    // клубы приезжают в нём идентификаторами, и без справочника подписать
    // встречу нечем (`BattleRound.of`).
    return switch ((battle, clubs)) {
      (AsyncData(value: final battle), AsyncData(value: final clubs)) =>
        _Meetings(
          battle: BattleRound.of(battle: battle, clubs: clubs.value),
        ),
      (AsyncError(:final error), _) => ScrollableStatus(
        child: LoadFailureView(
          error: error,
          onRetry: () => ref.invalidate(roundClubBattleProvider(round)),
        ),
      ),
      (_, AsyncError(:final error)) => ScrollableStatus(
        child: LoadFailureView(
          error: error,
          onRetry: () => ref.invalidate(teamsProvider),
        ),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

class _Meetings extends StatelessWidget {
  const _Meetings({required this.battle});

  final BattleRound battle;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final mine = battle.mine;
    final myClub = battle.myClub;

    if (mine == null && battle.others.isEmpty) {
      return ScrollableStatus(
        child: StatusView(
          icon: Icons.shield_outlined,
          title: l10n.clubBattleEmptyTitle,
          body: l10n.clubBattleEmptyBody,
        ),
      );
    }

    return ListView(
      // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
      // `RefreshIndicator` не срабатывает, когда содержимое короче экрана.
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.only(bottom: AppSpacing.xl),
      children: [
        const _HowItWorks(),
        if (myClub == null)
          const _NoClubNote()
        else if (mine == null)
          _Note(text: l10n.clubBattleClubIdle(myClub.name))
        else ...[
          SectionTitle(title: l10n.clubBattleMyMeeting),
          ClubMeetingCard(
            meeting: mine,
            myClub: myClub.id,
            threshold: battle.threshold,
            onMatchTap: () => context.push(AppRoutes.match(mine.match)),
            onClubTap: (club) => context.push(AppRoutes.team(club)),
          ),
        ],
        if (battle.others.isNotEmpty) ...[
          SectionTitle(
            // Заголовок зависит от того, показана ли своя встреча выше:
            // «остальные» без первой читалось бы как обрезанный список.
            title: mine == null
                ? l10n.clubBattleRoundMeetings
                : l10n.clubBattleOtherMeetings,
          ),
          for (final meeting in battle.others)
            ClubMeetingRow(
              meeting: meeting,
              onTap: () => context.push(AppRoutes.match(meeting.match)),
            ),
        ],
        SectionTitle(title: l10n.clubBattleTable),
        _Standings(myClub: myClub?.id),
      ],
    );
  }
}

/// Как устроена битва: одна короткая справка под заголовком экрана.
///
/// Без числа порога — он лежит в БД и меняется без релиза, а текст в ARB
/// устарел бы с первой правкой. Подпись, а не `NoticeCard`, — как пояснение
/// под заголовком на «Лигах»: карточка спорила бы со встречей тура.
class _HowItWorks extends StatelessWidget {
  const _HowItWorks();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.lg,
        AppSpacing.lg,
        AppSpacing.sm,
      ),
      child: Text(
        AppL10n.of(context).clubBattleHowItWorks,
        style: theme.textTheme.bodySmall?.copyWith(
          color: theme.colorScheme.onSurfaceVariant,
        ),
      ),
    );
  }
}

/// Таблица серии — своей загрузкой, а не вместе со встречами.
///
/// Точки две, и они независимы: отказ таблицы не должен уносить встречу тура,
/// ради которой экран и открыт.
class _Standings extends ConsumerWidget {
  const _Standings({required this.myClub});

  final int? myClub;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final standings = ref.watch(clubBattleStandingsProvider);
    final clubs = ref.watch(teamsProvider).value?.value ?? const <Team>[];

    return switch (standings) {
      AsyncData(:final value) => ClubBattleTable(
        rows: battleStandings(rows: value, clubs: clubs),
        myClub: myClub,
        onClubTap: (club) => context.push(AppRoutes.team(club)),
      ),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(clubBattleStandingsProvider),
      ),
      _ => const Padding(
        padding: EdgeInsets.all(AppSpacing.xl),
        child: Center(child: CircularProgressIndicator()),
      ),
    };
  }
}

/// Любимый клуб не выбран: за кого играть — неизвестно.
///
/// Плашкой поверх встреч, а не вместо экрана: сами встречи тура и таблица
/// серии от этого не пропадают, и человек видит, во что его зовут. Выбор клуба
/// живёт в профиле (`user.favorite_team`), второй его формы здесь не заводим —
/// тем же правилом, каким список лиг объясняет отсутствие клубной лиги.
class _NoClubNote extends StatelessWidget {
  const _NoClubNote();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return NoticeCard(
      margin: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(l10n.clubBattleNoClubTitle, style: theme.textTheme.titleSmall),
          const SizedBox(height: AppSpacing.xs),
          Text(l10n.clubBattleNoClubBody, style: theme.textTheme.bodySmall),
          const SizedBox(height: AppSpacing.md),
          FilledButton(
            // `go`, а не `push`: профиль — соседний таб, и переход обязан его
            // переключить (тот же приём у заметки про клубную лигу).
            onPressed: () => context.go(AppRoutes.profile),
            child: Text(l10n.clubBattleNoClubAction),
          ),
        ],
      ),
    );
  }
}

/// Клуб выбран, но в этом туре он не играет.
class _Note extends StatelessWidget {
  const _Note({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) => NoticeCard(
    margin: const EdgeInsets.all(AppSpacing.lg),
    child: Text(text, style: Theme.of(context).textTheme.bodyMedium),
  );
}
