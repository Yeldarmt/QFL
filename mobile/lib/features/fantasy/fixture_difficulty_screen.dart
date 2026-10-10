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
import 'package:qfl/core/widgets/scale_badge.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/fantasy/data/fixture_grid.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Ширина одной колонки-тура в сетке.
const _roundColumnWidth = 84.0;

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
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(AppL10n.of(context).fixtureDifficultyTitle)),
    body: const _Body(),
  );
}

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
        const SizedBox(height: AppSpacing.lg),
        SectionTitle(
          title: AppL10n.of(context).fixtureDifficultyExplainedTitle,
        ),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
          child: Text(
            AppL10n.of(context).fixtureDifficultyExplainedBody,
            style: Theme.of(context).textTheme.bodyMedium,
          ),
        ),
        const SizedBox(height: AppSpacing.xl),
      ],
    );
  }
}

/// Легенда шкалы: число, цвет и подпись каждого уровня — из `/config/`, не из
/// кода (§11, тот же источник, что красит карточку поля, список и панель
/// игрока).
class _Legend extends StatelessWidget {
  const _Legend({required this.scale});

  final Map<int, FixtureDifficultyLevel> scale;

  @override
  Widget build(BuildContext context) {
    if (scale.isEmpty) return const SizedBox.shrink();
    final theme = Theme.of(context);
    final levels = scale.values.toList()
      ..sort((a, b) => a.level.compareTo(b.level));

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.lg,
        AppSpacing.lg,
        0,
      ),
      child: Wrap(
        spacing: AppSpacing.md,
        runSpacing: AppSpacing.sm,
        children: [
          for (final level in levels)
            Row(
              mainAxisSize: MainAxisSize.min,
              children: [
                ScaleBadge(
                  value: '${level.level}',
                  color:
                      parseHexColor(level.color) ??
                      theme.colorScheme.surfaceContainerHighest,
                  semanticsLabel: level.name,
                ),
                const SizedBox(width: AppSpacing.xs),
                Text(level.name, style: theme.textTheme.bodySmall),
              ],
            ),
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
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Row(
        children: [
          Expanded(child: Text(l10n.standingsColumnClub, style: style)),
          for (final round in rounds)
            SizedBox(
              width: _roundColumnWidth,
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

    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          l10n.roundLabel(round.round),
          style: style,
          textAlign: TextAlign.center,
        ),
        Text(date, style: style, textAlign: TextAlign.center),
      ],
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
    final l10n = AppL10n.of(context);

    return Padding(
      // По `xs` сверху и снизу: между цветными ячейками соседних клубов выходит
      // зазор `sm`, а линий между строками нет.
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.xs,
      ),
      child: Row(
        children: [
          Expanded(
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
            SizedBox(
              width: _roundColumnWidth,
              child: Center(
                child: matches.isEmpty
                    ? Text(l10n.valueMissing, style: theme.textTheme.bodySmall)
                    : Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          for (final opponent in matches)
                            OpponentLabel(opponent: opponent, isTight: true),
                        ],
                      ),
              ),
            ),
        ],
      ),
    );
  }
}
