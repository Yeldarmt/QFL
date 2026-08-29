import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/features/matches/data/live_overlay.dart';
import 'package:qfl/features/matches/matches_providers.dart';
import 'package:qfl/features/matches/widgets/data_age_banner.dart';
import 'package:qfl/features/matches/widgets/match_card.dart';
import 'package:qfl/features/matches/widgets/round_strip.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Матчи: лента туров и карточки матчей выбранного тура (§2.1).
class MatchesScreen extends StatelessWidget {
  /// Создаёт экран матчей.
  const MatchesScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).navMatches)),
        body: const _Calendar(),
      );
}

/// Календарь сезона: лента туров и содержимое выбранного тура.
class _Calendar extends ConsumerWidget {
  const _Calendar();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final rounds = ref.watch(roundsProvider);

    return switch (rounds) {
      AsyncData(:final value) => _RoundsView(rounds: value),
      AsyncError(:final error) => _LoadFailure(
          error: error,
          onRetry: () => ref.invalidate(roundsProvider),
        ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

class _RoundsView extends ConsumerWidget {
  const _RoundsView({required this.rounds});

  final Cached<List<Round>> rounds;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final visibleRound = ref.watch(visibleRoundProvider);

    if (rounds.value.isEmpty) {
      return StatusView(
        icon: Icons.event_busy_outlined,
        title: l10n.calendarEmptyTitle,
        body: l10n.calendarEmptyBody,
      );
    }

    // Живой счёт читается здесь, а не внутри списка матчей, и это не
    // косметика: при переключении тура список на кадр уходит в загрузку, а
    // вместе с ним пропадал бы единственный подписчик `liveMatchesProvider`
    // — провайдер уничтожался бы и тут же создавался заново, давая лишний
    // запрос вне тридцатисекундного такта (находка devtools-verify).
    //
    // Условие на `TickerMode` остаётся: go_router держит соседние вкладки в
    // дереве, но выключает у них тикеры, и без проверки опрос шёл бы с
    // экрана таблицы.
    final live = TickerMode.valuesOf(context).enabled
        ? ref.watch(liveMatchesProvider).value
        : null;

    return Column(
      children: [
        RoundStrip(
          rounds: [for (final round in rounds.value) round.round],
          selected: visibleRound,
          onSelected: ref.read(selectedRoundProvider.notifier).select,
        ),
        Expanded(child: _RoundMatches(live: live ?? const [])),
      ],
    );
  }
}

class _RoundMatches extends ConsumerWidget {
  const _RoundMatches({required this.live});

  /// Идущие матчи, наложенные поверх списка тура.
  final List<MatchList> live;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final matches = ref.watch(roundMatchesProvider);

    return switch (matches) {
      AsyncData(:final value) => _MatchesList(matches: value, live: live),
      AsyncError(:final error) => _LoadFailure(
          error: error,
          onRetry: () => ref.invalidate(roundMatchesProvider),
        ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

class _MatchesList extends ConsumerWidget {
  const _MatchesList({required this.matches, required this.live});

  final Cached<List<MatchList>> matches;

  final List<MatchList> live;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final shown = applyLiveOverlay(matches.value, live);

    return Column(
      children: [
        if (matches.isStale) DataAgeBanner(fetchedAt: matches.fetchedAt),
        Expanded(
          child: RefreshIndicator(
            onRefresh: ref.read(roundMatchesProvider.notifier).refresh,
            child: shown.isEmpty
                // Лента показывает только опубликованный календарь — туры без
                // матчей бэкенд не отдаёт (решение от 2026-08-29), поэтому
                // сюда попадает лишь тур, из которого матчи убрали после того,
                // как он открылся. Пустой список без объяснения читался бы как
                // сбой загрузки.
                ? _ScrollableStatus(
                    child: StatusView(
                      icon: Icons.event_note_outlined,
                      title: l10n.scheduleTbdTitle,
                      body: l10n.scheduleTbdBody,
                    ),
                  )
                : ListView.separated(
                    padding: const EdgeInsets.all(AppSpacing.lg),
                    itemCount: shown.length,
                    separatorBuilder: (context, index) =>
                        const SizedBox(height: AppSpacing.md),
                    itemBuilder: (context, index) =>
                        MatchCard(match: shown[index]),
                  ),
          ),
        ),
      ],
    );
  }
}

/// Ошибка загрузки, когда показать нечего.
///
/// Кеш сюда не попадает: пока он есть, §3.4 требует показать его с плашкой
/// возраста, а не экран ошибки. Разделение «нет сети» и «сервер ответил
/// ошибкой» пользователю не косметика: в первом случае помогает он сам, во
/// втором — только ожидание.
class _LoadFailure extends StatelessWidget {
  const _LoadFailure({required this.error, required this.onRetry});

  final Object error;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final isOffline = error is ApiUnavailable || error is ApiTimeout;

    return StatusView(
      icon: isOffline ? Icons.wifi_off_outlined : Icons.error_outline,
      title: isOffline ? l10n.offlineTitle : l10n.loadErrorTitle,
      body: isOffline ? l10n.offlineBody : l10n.loadErrorBody,
      action: FilledButton(onPressed: onRetry, child: Text(l10n.retry)),
    );
  }
}

/// Состояние без содержимого, которое всё равно можно потянуть для обновления.
///
/// Обычный `Center` жест обновления не ловит: `RefreshIndicator` слушает
/// прокрутку, а прокручивать в пустом экране нечего.
class _ScrollableStatus extends StatelessWidget {
  const _ScrollableStatus({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context) => LayoutBuilder(
        builder: (context, constraints) => SingleChildScrollView(
          physics: const AlwaysScrollableScrollPhysics(),
          child: ConstrainedBox(
            constraints: BoxConstraints(minHeight: constraints.maxHeight),
            child: child,
          ),
        ),
      );
}
