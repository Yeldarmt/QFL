import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/core/widgets/round_strip.dart';
import 'package:qfl/core/widgets/scrollable_status.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/fantasy/data/round_choice.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/round_points_providers.dart';
import 'package:qfl/features/fantasy/widgets/player_points_tile.dart';
import 'package:qfl/features/fantasy/widgets/round_total_card.dart';
import 'package:qfl/features/share/round_share_button.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Экран очков за тур с расшифровкой по каждому игроку (§4.3).
///
/// §4.3 называет расшифровку самой важной технической частью продукта: при
/// первом спорном случае она либо объясняет число, либо теряет доверие ко всему
/// продукту. Поэтому здесь ничего не сворачивается в сумму — ни удвоение
/// капитана, ни штраф за трансферы, ни отменённое после VAR начисление.
///
/// Чужая расшифровка ([team]) экраном пока не открывается: вход в неё — из
/// таблицы лиги, а лиги приходят следующим этапом. Поддержка здесь есть, чтобы
/// этап 7 добавлял к экрану ссылку, а не второй экран.
class PointsScreen extends ConsumerStatefulWidget {
  /// Создаёт экран очков.
  const PointsScreen({this.team, super.key});

  /// Чужая команда; `null` — своя.
  final int? team;

  @override
  ConsumerState<PointsScreen> createState() => _PointsScreenState();
}

class _PointsScreenState extends ConsumerState<PointsScreen> {
  /// Выбранный тур; `null` — не выбирали, действует тур по умолчанию.
  ///
  /// Пустое состояние до первого выбора важно: серия приезжает асинхронно, и
  /// тур по умолчанию известен только после неё. Записать его заранее нечем, а
  /// переписывать при каждой загрузке серии значило бы отменять выбор человека
  /// на первом же обновлении.
  int? _selected;

  @override
  void initState() {
    super.initState();
    // §9 просит знать, доходят ли до расшифровки вообще: §4.3 называет её
    // самой важной технической частью продукта, и экран, который не открывают,
    // означал бы, что доверие строить нечем.
    ref.read(analyticsProvider).send(
          AnalyticsEvent.pointsScreenOpened(isOwn: widget.team == null),
        );
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final series = ref.watch(fantasySeriesProvider);

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.pointsTitle),
        actions: [
          // Кнопка живёт в шапке, а не у карточки итога: делятся экраном, а не
          // одним его блоком, и на «Моей команде» она стоит там же.
          //
          // Показывается, только когда делиться есть чем: тур подведён и это
          // своя команда. Чужой расшифровкой человек не хвастается, а
          // неподведённый тур отдал бы картинку с нулём вместо итога.
          if (_shareable(series.value?.value.rounds) case final breakdown?)
            RoundShareButton(breakdown: breakdown),
        ],
      ),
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

  /// Расшифровка выбранного тура, если ею можно поделиться; иначе `null`.
  ///
  /// Читает те же провайдеры, что и тело экрана, и той же парой «тур —
  /// команда»: это одна подписка, а не второй запрос.
  RoundBreakdown? _shareable(List<FantasyRoundShort>? rounds) {
    // Чужой расшифровкой не делятся: экран умеет открывать команду соперника
    // по лиге, и картинка «мой состав» с его очками была бы неправдой.
    if (widget.team != null || rounds == null || rounds.isEmpty) return null;

    final selected =
        _selected ?? roundToShow(rounds, ref.watch(clockProvider)())!.round;
    final breakdown = ref
        .watch(roundPointsProvider((round: selected, team: widget.team)))
        .value;
    if (breakdown == null) return null;

    // Неподведённый тур: очки не считали ни разу, и картинка показала бы ноль
    // там, где итога просто нет (§4.3). Пустой состав — тур, в котором команды
    // ещё не было.
    return breakdown.isCounted && breakdown.lines.isNotEmpty ? breakdown : null;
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
    final query = (round: selected, team: widget.team);
    // Подписка на живой опрос: провайдер сам решает, тикать ли, — тикает только
    // в статусе `live` и только пока экран открыт.
    ref.watch(liveRoundPointsProvider(query));
    final points = ref.watch(roundPointsProvider(query));

    return Column(
      children: [
        RoundStrip(
          rounds: [for (final round in rounds) round.round],
          selected: selected,
          onSelected: (round) => setState(() => _selected = round),
        ),
        Expanded(
          child: RefreshIndicator(
            onRefresh: () =>
                ref.read(roundPointsProvider(query).notifier).refresh(),
            child: switch (points) {
              AsyncData(:final value) => _Breakdown(breakdown: value),
              AsyncError(:final error) => ScrollableStatus(
                child: LoadFailureView(
                  error: error,
                  onRetry: () => ref.invalidate(roundPointsProvider(query)),
                ),
              ),
              _ => const Center(child: CircularProgressIndicator()),
            },
          ),
        ),
      ],
    );
  }
}

class _Breakdown extends StatelessWidget {
  const _Breakdown({required this.breakdown});

  final RoundBreakdown breakdown;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    // Состава в туре не было вовсе — команда завелась позже. Нули объяснили бы
    // это как «ничего не набрал», то есть не объяснили бы.
    if (breakdown.lines.isEmpty) {
      return ScrollableStatus(
        child: StatusView(
          icon: Icons.groups_outlined,
          title: l10n.pointsNoSquadTitle,
        ),
      );
    }

    return ListView(
      // Физика задаётся явно, иначе жест «потянуть вниз» не работает:
      // `RefreshIndicator` не срабатывает, когда содержимое короче
      // экрана и прокручивать нечего.
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.only(bottom: AppSpacing.xxl),
      children: [
        // «Ещё не считали» — не то же самое, что «набрал ноль»: итог нулём
        // соврал бы, что тур уже подвели.
        if (!breakdown.isCounted)
          Padding(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: Text(
              l10n.pointsNotCountedYet,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          )
        else
          RoundTotalCard(breakdown: breakdown),
        SectionTitle(title: l10n.pointsStarters),
        for (final (_, lines) in breakdown.starters)
          for (final line in lines) PlayerPointsTile(line: line),
        SectionTitle(title: l10n.pointsBench),
        for (final line in breakdown.bench) PlayerPointsTile(line: line),
      ],
    );
  }
}
