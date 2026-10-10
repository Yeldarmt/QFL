import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/load_failure_view.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/fantasy/data/fixture_grid.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/widgets/fixture_cell.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Сетка сложности соперника (FDR): клубы серии на все её туры, полосами по
/// [fixtureGridBandSize] (недели 12b).
///
/// Данные уже в клиенте целиком — тот же ответ `/fantasy/series/current/`,
/// на котором стоят дом и трансферы (§6.3): второй сети экран не открывает,
/// только показывает то, что панель игрока обрезает до трёх туров вперёд.
class FixtureDifficultyScreen extends StatelessWidget {
  /// Создаёт сетку FDR.
  const FixtureDifficultyScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Scaffold(
      appBar: AppBar(
        title: Text(l10n.fixtureDifficultyTitle),
        actions: [
          IconButton(
            icon: const Icon(Icons.info_outline),
            tooltip: l10n.fixtureDifficultyExplainTooltip,
            onPressed: () => _showExplanation(context),
          ),
        ],
      ),
      body: const _Body(),
    );
  }
}

/// Пояснение FDR нижним листом: в сетке оно не стоит текстом, чтобы не
/// уводить таблицу за экран.
Future<void> _showExplanation(BuildContext context) =>
    showModalBottomSheet<void>(
      context: context,
      useSafeArea: true,
      // Без этого лист ограничен 9/16 экрана, и казахский текст при крупном
      // шрифте на 360 dp в него не влезал.
      isScrollControlled: true,
      builder: (context) {
        final l10n = AppL10n.of(context);
        final theme = Theme.of(context);

        return SingleChildScrollView(
          padding: const EdgeInsets.all(AppSpacing.lg),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Semantics(
                header: true,
                child: Text(
                  l10n.fixtureDifficultyExplainedTitle,
                  style: theme.textTheme.titleMedium,
                ),
              ),
              const SizedBox(height: AppSpacing.sm),
              Text(
                l10n.fixtureDifficultyExplainedBody,
                style: theme.textTheme.bodyMedium,
              ),
            ],
          ),
        );
      },
    );

class _Body extends ConsumerWidget {
  const _Body();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final series = ref.watch(fantasySeriesProvider);

    return switch (series) {
      AsyncData(:final value) => _Teams(series: value),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(fantasySeriesProvider),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

/// Ждёт справочник клубов рядом с уже загруженной серией.
class _Teams extends ConsumerWidget {
  const _Teams({required this.series});

  final Cached<FantasySeries> series;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final teams = ref.watch(teamsProvider);

    return switch (teams) {
      AsyncData(:final value) => _Grid(series: series, teams: value),
      AsyncError(:final error) => LoadFailureView(
        error: error,
        onRetry: () => ref.invalidate(teamsProvider),
      ),
      _ => const Center(child: CircularProgressIndicator()),
    };
  }
}

class _Grid extends ConsumerStatefulWidget {
  const _Grid({required this.series, required this.teams});

  final Cached<FantasySeries> series;
  final Cached<List<Team>> teams;

  @override
  ConsumerState<_Grid> createState() => _GridState();
}

class _GridState extends ConsumerState<_Grid> {
  late List<List<FantasyRoundShort>> _bands = fixtureGridBands(
    widget.series.value.rounds,
  );
  int _band = 0;

  @override
  void didUpdateWidget(_Grid oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Серия могла обновиться из сети между кадрами (новый тур, снятая
    // заморозка) — полосы обязаны пересчитаться, иначе полоса продолжала бы
    // резать список по старому числу туров.
    if (oldWidget.series.value.rounds != widget.series.value.rounds) {
      _bands = fixtureGridBands(widget.series.value.rounds);
      if (_band >= _bands.length) {
        _band = _bands.isEmpty ? 0 : _bands.length - 1;
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final scale = ref.watch(fixtureDifficultyProvider);
    final clubs = widget.teams.value;
    final bands = _bands;
    // Пустая серия недостижима на практике (туры заводятся все разом при
    // создании серии), поэтому здесь нет отдельного пустого состояния —
    // таблица просто не рисует колонок, если это когда-нибудь случится.
    final band = bands.isEmpty ? const <FantasyRoundShort>[] : bands[_band];
    final opponentsByRound = [
      for (final round in band)
        RoundOpponents.of(fixtures: round.fixtures, clubs: clubs),
    ];

    return ListView(
      children: [
        if (widget.series.isStale)
          DataAgeBanner(fetchedAt: widget.series.fetchedAt),
        _Legend(scale: scale),
        if (bands.length > 1)
          _BandNav(
            canGoBack: _band > 0,
            canGoForward: _band < bands.length - 1,
            onBack: () => setState(() => _band -= 1),
            onForward: () => setState(() => _band += 1),
          ),
        _HeaderRow(rounds: band),
        // Разделитель один — под шапкой столбцов. Между клубами линий нет:
        // строки разделяет зазор между цветными ячейками, а не черта.
        const Divider(height: 1),
        for (final club in clubs)
          _ClubRow(
            club: club,
            opponents: [
              for (final round in opponentsByRound) round.of(club.id),
            ],
          ),
        const SizedBox(height: AppSpacing.xl),
      ],
    );
  }
}

/// Легенда шкалы одной строкой: «Легко», пять цветных сегментов, «Сложно».
///
/// Цвета и имена уровней — из `/config/`, не из кода (§11, тот же источник,
/// что красит ячейки сетки). Имя уровня звучит вслух на сегменте: цвет
/// скринридер не произносит.
class _Legend extends StatelessWidget {
  const _Legend({required this.scale});

  final Map<int, FixtureDifficultyLevel> scale;

  @override
  Widget build(BuildContext context) {
    if (scale.isEmpty) return const SizedBox.shrink();
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final levels = scale.values.toList()
      ..sort((a, b) => a.level.compareTo(b.level));

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.lg,
        AppSpacing.lg,
        0,
      ),
      child: Row(
        children: [
          Text(l10n.fixtureDifficultyEasy, style: theme.textTheme.bodySmall),
          const SizedBox(width: AppSpacing.sm),
          for (final level in levels)
            Expanded(
              child: Semantics(
                container: true,
                label: level.name,
                child: ExcludeSemantics(
                  child: Container(
                    height: AppSizes.legendSegment,
                    margin: const EdgeInsets.symmetric(
                      horizontal: AppSpacing.xs / 2,
                    ),
                    decoration: BoxDecoration(
                      color:
                          parseHexColor(level.color) ??
                          theme.colorScheme.surfaceContainerHighest,
                      borderRadius: BorderRadius.circular(AppRadius.xs),
                    ),
                  ),
                ),
              ),
            ),
          const SizedBox(width: AppSpacing.sm),
          Text(l10n.fixtureDifficultyHard, style: theme.textTheme.bodySmall),
        ],
      ),
    );
  }
}

/// Кнопки перелистывания полосы — на всю ширину, как на макете FPL.
class _BandNav extends StatelessWidget {
  const _BandNav({
    required this.canGoBack,
    required this.canGoForward,
    required this.onBack,
    required this.onForward,
  });

  final bool canGoBack;
  final bool canGoForward;
  final VoidCallback onBack;
  final VoidCallback onForward;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Row(
        children: [
          Expanded(
            child: OutlinedButton.icon(
              onPressed: canGoBack ? onBack : null,
              icon: const Icon(Icons.chevron_left),
              label: Text(l10n.fixtureGridPreviousRounds),
            ),
          ),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: OutlinedButton.icon(
              onPressed: canGoForward ? onForward : null,
              icon: const Icon(Icons.chevron_right),
              label: Text(l10n.fixtureGridNextRounds),
            ),
          ),
        ],
      ),
    );
  }
}

/// Строка заголовка: колонка клуба и номер с датой каждого тура полосы.
class _HeaderRow extends StatelessWidget {
  const _HeaderRow({required this.rounds});

  final List<FantasyRoundShort> rounds;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final style = theme.textTheme.labelSmall?.copyWith(
      color: theme.colorScheme.onSurfaceVariant,
    );

    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.sm,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        children: [
          SizedBox(
            width: AppSizes.fixtureClubColumn,
            child: Text(l10n.standingsColumnClub, style: style),
          ),
          for (final round in rounds)
            Expanded(
              child: _RoundHeader(round: round, style: style),
            ),
        ],
      ),
    );
  }
}

class _RoundHeader extends ConsumerWidget {
  const _RoundHeader({required this.round, this.style});

  final FantasyRoundShort round;
  final TextStyle? style;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final leagueTime = ref.watch(leagueTimeProvider);
    final date = leagueTime.formatDate(round.deadlineAt, l10n.localeName);

    return FittedBox(
      fit: BoxFit.scaleDown,
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Text(
            l10n.roundLabel(round.round),
            style: style,
            textAlign: TextAlign.center,
          ),
          Text(date, style: style, textAlign: TextAlign.center),
        ],
      ),
    );
  }
}

/// Строка клуба: логотип, название и сложность каждого матча полосы.
class _ClubRow extends StatelessWidget {
  const _ClubRow({required this.club, required this.opponents});

  final Team club;

  /// Соперники клуба по каждому туру полосы, в том же порядке — список,
  /// потому что сдвоенный тур законно отдаёт двух сразу (§4.4).
  final List<List<Opponent>> opponents;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      // По `xs` сверху и снизу: между плашками соседних клубов выходит зазор
      // `sm`, а линий между строками нет.
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.sm,
        vertical: AppSpacing.xs,
      ),
      child: Row(
        children: [
          SizedBox(
            width: AppSizes.fixtureClubColumn,
            child: Row(
              children: [
                ClubLogo(
                  name: club.name,
                  logoUrl: club.logoUrl,
                  colorHex: club.primaryColor,
                  size: AppSizes.clubLogoTable,
                ),
                const SizedBox(width: AppSpacing.sm),
                Expanded(
                  child: Text(
                    club.name,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: theme.textTheme.bodyMedium,
                  ),
                ),
              ],
            ),
          ),
          for (final matches in opponents)
            Expanded(
              child: Padding(
                padding: const EdgeInsets.symmetric(
                  horizontal: AppSpacing.xs / 2,
                ),
                child: FixtureCell(opponents: matches),
              ),
            ),
        ],
      ),
    );
  }
}
