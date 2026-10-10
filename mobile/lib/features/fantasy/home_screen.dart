import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/core/widgets/team_emblem.dart';
import 'package:qfl/features/fantasy/data/round_choice.dart';
import 'package:qfl/features/fantasy/data/round_lock.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/round_summary_providers.dart';
import 'package:qfl/features/fantasy/widgets/deadline_countdown.dart';
import 'package:qfl/features/fantasy/widgets/header_fact.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Дом фэнтези: тур позади, тур впереди и входы во всё остальное.
///
/// Экран отвечает на два вопроса сразу: «сколько я набрал и много ли это» —
/// тройкой «среднее — мои очки — максимум» за последний подведённый тур, — и
/// «сколько осталось до следующего дедлайна». Всё прочее здесь ссылка, а не
/// содержимое: состав правят на «Моей команде», трансферы делают на своём
/// экране, расшифровку читают на своём.
///
/// Тур для тройки — последний, чей дедлайн прошёл (`lastPlayedRound`: отбор
/// `roundToShow` экрана очков без его запасного первого тура): разные туры на
/// доме и в расшифровке, открытой отсюда же, читались бы как расхождение в
/// числах. До дедлайна первого тура тройки нет, и тур назван на доме один раз.
class FantasyHomeScreen extends StatelessWidget {
  /// Создаёт дом фэнтези.
  const FantasyHomeScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(AppL10n.of(context).fantasyHomeTitle)),
    // Фэнтези требует аккаунта (§4.5): заголовок и нижняя навигация остаются,
    // содержимое подменяется приглашением войти.
    body: const AccountGuard(child: _Home()),
  );
}

/// Уводит на «Мою команду».
///
/// Переходом: корень таба — дом (гейт 1 недели 11), состав лежит под ним, и
/// возврат с него ведёт сюда же.
void _openMyTeam(BuildContext context) => context.push(AppRoutes.fantasyTeam);

class _Home extends ConsumerWidget {
  const _Home();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final team = ref.watch(myTeamProvider);

    return switch (team) {
      // Команды нет — дом зовёт её завести, а не показывает нули: тройка из
      // нулей прочиталась бы как сыгранный и проигранный тур.
      AsyncData(value: null) => const _NoTeam(),
      AsyncData(:final value?) => _Team(team: value),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(myTeamProvider),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

/// Приглашение завести команду.
///
/// Приглашением с кнопкой, а не формой: форма живёт на «Моей команде», и
/// второй её вход развёл бы два места заведения одной и той же команды
/// (решение kickoff этапа 3 недели 11).
class _NoTeam extends StatelessWidget {
  const _NoTeam();

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return StatusView(
      icon: Icons.groups_outlined,
      title: l10n.fantasyHomeNoTeamTitle,
      body: l10n.fantasyHomeNoTeamBody,
      action: FilledButton(
        onPressed: () => _openMyTeam(context),
        child: Text(l10n.fantasyCreateTeamAction),
      ),
    );
  }
}

/// Дом команды: тур позади, тур впереди и кнопки.
///
/// `StatefulWidget` ради флага заморозки — по той же причине, что и на «Моей
/// команде»: дедлайн может пройти, пока дом открыт, и тогда править состав уже
/// нельзя. Сервер об этом не спрашивают, момент известен и так, а перечитывать
/// команду в эту секунду хуже — на слабой сети дом замер бы с живыми кнопками
/// ровно тогда, когда тур уже закрыт.
class _Team extends ConsumerStatefulWidget {
  const _Team({required this.team});

  final MyTeam team;

  @override
  ConsumerState<_Team> createState() => _TeamState();
}

class _TeamState extends ConsumerState<_Team> {
  /// Дедлайн уже прошёл: либо был позади при открытии, либо прошёл на глазах.
  late bool _isLocked;

  @override
  void initState() {
    super.initState();
    // Начальное состояние берётся у часов, а не только у отсчёта: отсчёт зовёт
    // `onExpired` на ПЕРЕХОДЕ, а у дома, открытого после дедлайна, перехода не
    // будет — и кнопка трансферов оставалась живой (финальное ревью недели 11).
    _isLocked = roundLockedNow(widget.team.round, ref.read(clockProvider)());
  }

  @override
  void didUpdateWidget(_Team oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Приехал другой тур — прежняя заморозка к нему не относится.
    if (oldWidget.team.round?.id != widget.team.round?.id) {
      _isLocked = roundLockedNow(widget.team.round, ref.read(clockProvider)());
    }
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final team = widget.team;
    // Открытый тур — тот, который правят. Его нет между сериями и после
    // последнего тура: тогда дом остаётся домом, но править нечего.
    final round = team.round;
    // Тур закрыт и правка невозможна: либо открытого тура нет вовсе, либо его
    // дедлайн прошёл у человека на глазах.
    final isLocked = round == null || _isLocked;

    return ListView(
      padding: const EdgeInsets.only(bottom: AppSpacing.xxl),
      children: [
        _TeamLine(team: team),
        const _LastRound(),
        if (round != null) ...[
          SectionTitle(title: l10n.roundLabel(round.round)),
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
            child: HeaderFact(
              label: l10n.fantasyDeadlineLabel,
              // Отсчёт остаётся на месте и после дедлайна: он же и говорит
              // словами «тур закрыт» — иначе кнопки гасли бы без объяснения.
              child: DeadlineCountdown(
                deadline: round.deadlineAt,
                onExpired: () => setState(() => _isLocked = true),
              ),
            ),
          ),
        ],
        Padding(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              // Порядок со снимка FPL: состав, трансферы, расшифровка.
              //
              // Состав открывается всегда, даже когда открытого тура нет:
              // дом — единственный вход в него (он корень таба), и неактивная
              // кнопка означала бы, что между турами свой состав нельзя даже
              // посмотреть. Правку там запрещает сам экран — замок «Тур
              // жабылды» на нём с недели 10. Трансферы гаснут: трансфера в
              // закрытом туре не существует, а прочитать его можно иконкой из
              // шапки состава.
              FilledButton(
                onPressed: () => _openMyTeam(context),
                child: Text(l10n.fantasyHomePickTeam),
              ),
              const SizedBox(height: AppSpacing.sm),
              OutlinedButton(
                onPressed: isLocked
                    ? null
                    : () => context.push(AppRoutes.fantasyTransfers),
                child: Text(l10n.transfersTitle),
              ),
              const SizedBox(height: AppSpacing.sm),
              OutlinedButton(
                onPressed: () => context.push(AppRoutes.fantasyPoints),
                child: Text(l10n.fantasyHomeRecap),
              ),
            ],
          ),
        ),
        SectionTitle(title: l10n.fantasyHomeMore),
        // Список ссылок снимка сведён к тем, за которыми есть экран: «Price
        // Changes» и «Player Statistics» закрыты гейтами недели 11 (данных
        // под них нет и не будет, см. STAGES.md недели 12b).
        ListTile(
          leading: const Icon(Icons.shield_outlined),
          title: Text(l10n.clubBattleTitle),
          trailing: const Icon(Icons.chevron_right),
          // `go`, а не `push`: битва живёт в ветке лиг, и переход обязан
          // переключить таб, а не положить её поверх дома.
          onTap: () => context.go(AppRoutes.clubBattle),
        ),
        ListTile(
          leading: const Icon(Icons.grid_on_outlined),
          title: Text(l10n.fixtureDifficultyTitle),
          trailing: const Icon(Icons.chevron_right),
          // `push`, а не `go`: сетка живёт в той же ветке фэнтези, что и
          // трансферы с очками (неделя 12b), — переход кладёт её поверх дома,
          // а не переключает таб. Заменяет прежнюю ссылку на календарь
          // (решение kickoff этапа 1): «Матчи» остаются доступны нижней
          // навигацией, вход в сетку с дома был нужнее второго входа в тот же
          // таб.
          onTap: () => context.push(AppRoutes.fantasyFixtures),
        ),
        ListTile(
          leading: const Icon(Icons.list_alt_outlined),
          title: Text(l10n.priceListTitle),
          trailing: const Icon(Icons.chevron_right),
          // `push`, а не `go`, по той же причине, что и сетка FDR рядом: экран
          // принадлежит табу фэнтези, и возврат с него ведёт на дом. Второй
          // вход в тот же экран — кнопкой AppBar трансферов (kickoff этапа 2
          // недели 12b): витрина не привязана к сборке состава, и открывать
          // её нужно и без похода в трансферы.
          onTap: () => context.push(AppRoutes.fantasyPriceList),
        ),
      ],
    );
  }
}

/// Эмблема и название команды.
///
/// Второй строки со снимка FPL (имя владельца) нет: имени человека в профиле
/// не заведено вовсе — только номер телефона, а он в шапку не ставится.
class _TeamLine extends StatelessWidget {
  const _TeamLine({required this.team});

  final MyTeam team;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Row(
        children: [
          TeamEmblem(symbol: team.emblemSymbol, color: team.emblemColor),
          const SizedBox(width: AppSpacing.md),
          Expanded(
            child: Text(team.name, style: theme.textTheme.titleLarge),
          ),
        ],
      ),
    );
  }
}

/// Последний подведённый тур: среднее, свои очки и максимум серии.
class _LastRound extends ConsumerWidget {
  const _LastRound();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final series = ref.watch(fantasySeriesProvider);

    return switch (series) {
      AsyncData(:final value) => _rounds(ref, value.value.rounds, l10n),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(fantasySeriesProvider),
      ),
      _ => const _Loading(),
    };
  }

  Widget _rounds(WidgetRef ref, List<FantasyRoundShort> rounds, AppL10n l10n) {
    if (rounds.isEmpty) {
      // Защитная ветка: серия без единого тура. Строки взяты те же, что у
      // «нет открытого тура», сознательно — своих они не заслуживают, пока
      // случай недостижим (`series.rounds_of` отдаёт туры всегда).
      return StatusView(
        icon: Icons.event_busy_outlined,
        title: l10n.fantasyNoRoundTitle,
        body: l10n.fantasyNoRoundBody,
      );
    }

    // Последний тур, чей дедлайн прошёл, — как на экране очков. До дедлайна
    // первого тура его нет, и блока итогов нет вовсе (как у FPL): «очки ещё не
    // подводили» под заголовком уже ждущего тура читалось бы вторым
    // заголовком того же самого тура.
    final last = lastPlayedRound(rounds, ref.watch(clockProvider)());
    if (last == null) return const SizedBox.shrink();

    final summary = ref.watch(roundSummaryProvider(last.round));

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        SectionTitle(title: l10n.fantasyHomeRoundResults(last.round)),
        switch (summary) {
          AsyncData(:final value) => _Summary(summary: value),
          AsyncError(:final error) => LoadFailureView(
            error: error,
            onRetry: () => ref.invalidate(roundSummaryProvider(last.round)),
          ),
          _ => const _Loading(),
        },
      ],
    );
  }
}

/// Тройка «среднее — мои очки — максимум».
class _Summary extends StatelessWidget {
  const _Summary({required this.summary});

  final RoundSummary summary;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final average = summary.average;

    // Тур не подведён: итога нет ни у кого. Ноль в тройке прочитался бы как
    // «все сыграли и не набрали» — то же правило, что на экране очков (§4.3).
    if (average == null) {
      return Padding(
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
        child: Text(
          l10n.pointsNotCountedYet,
          style: Theme.of(context).textTheme.bodyMedium,
        ),
      );
    }

    final highestTeam = summary.highestTeam;

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: HeaderFact(
              label: l10n.fantasyHomeAverage,
              value: '$average',
            ),
          ),
          Expanded(
            child: _Opens(
              onTap: () => context.push(AppRoutes.fantasyPoints),
              child: HeaderFact(
                label: l10n.fantasyHomeMyPoints,
                // Итога может не быть: команда завелась позже этого тура.
                value: summary.myTotal?.toString() ?? l10n.valueMissing,
              ),
            ),
          ),
          Expanded(
            child: _Opens(
              // Чужая расшифровка открывается после дедлайна, а тур здесь
              // подведён — то есть дедлайн позади по определению.
              onTap: highestTeam == null
                  ? null
                  : () => context.push(
                      AppRoutes.fantasyTeamPoints(highestTeam.id),
                    ),
              child: HeaderFact(
                label: l10n.fantasyHomeHighest,
                value: summary.highest?.toString() ?? l10n.valueMissing,
                hint: highestTeam?.name,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Факт, который открывает свой экран; [onTap] `null` — открывать нечего.
class _Opens extends StatelessWidget {
  const _Opens({required this.child, this.onTap});

  final Widget child;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final onTap = this.onTap;
    if (onTap == null) return child;

    // Кнопкой для скринридера, а не просто нажимаемой областью: факт «максимум
    // тура» открывает чужую расшифровку, и вслух это обязано называться
    // действием — иначе о нём узнают только те, кто видит подсветку нажатия.
    return Semantics(
      button: true,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppRadius.sm),
        child: child,
      ),
    );
  }
}

class _Loading extends StatelessWidget {
  const _Loading();

  @override
  Widget build(BuildContext context) => const Padding(
    padding: EdgeInsets.all(AppSpacing.xl),
    child: Center(child: CircularProgressIndicator()),
  );
}
