import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/data_age_banner.dart';
import 'package:qfl/core/widgets/explanation_sheet.dart';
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
            onPressed: () => showExplanationSheet(
              context,
              title: l10n.fixtureDifficultyExplainedTitle,
              body: l10n.fixtureDifficultyExplainedBody,
            ),
          ),
        ],
      ),
      body: const _Body(),
    );
  }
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

    final bodyStyle = Theme.of(context).textTheme.bodyMedium;
    // `Text` сам делает шрифт жирным при «Жирном шрифте» iOS, а `TextPainter`
    // нет — без этого мерка выходила уже, чем имя на экране, и самое длинное
    // название уходило в многоточие.
    final nameStyle = MediaQuery.boldTextOf(context)
        ? bodyStyle?.merge(const TextStyle(fontWeight: FontWeight.bold))
        : bodyStyle;
    final textScaler = MediaQuery.textScalerOf(context);
    final textDirection = Directionality.of(context);

    return LayoutBuilder(
      builder: (context, constraints) {
        // Колонка клуба — по самому длинному названию, а не числом: имена
        // приходят из справочника, и кегль системы меняет их ширину. Туры
        // стоят за ней фиксированными колонками, потолок — остаток ширины
        // после них (на крупном кегле название уходит в многоточие).
        var longest = 0.0;
        for (final club in clubs) {
          final painter = TextPainter(
            text: TextSpan(text: club.name, style: nameStyle),
            textDirection: textDirection,
            textScaler: textScaler,
            maxLines: 1,
          )..layout();
          longest = math.max(longest, painter.width);
          painter.dispose();
        }
        final wanted =
            AppSizes.clubLogoTable + AppSpacing.sm + longest.ceilToDouble();
        final room =
            constraints.maxWidth -
            2 * AppSpacing.sm -
            band.length * AppSizes.fixtureRoundColumn;
        final clubColumn = math.min(wanted, math.max<double>(room, 0));

        return _list(
          context,
          scale: scale,
          clubs: clubs,
          bands: bands,
          band: band,
          opponentsByRound: opponentsByRound,
          clubColumn: clubColumn,
        );
      },
    );
  }

  Widget _list(
    BuildContext context, {
    required Map<int, FixtureDifficultyLevel> scale,
    required List<Team> clubs,
    required List<List<FantasyRoundShort>> bands,
    required List<FantasyRoundShort> band,
    required List<RoundOpponents> opponentsByRound,
    required double clubColumn,
  }) {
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
        _HeaderRow(rounds: band, clubColumn: clubColumn),
        // Разделитель один — под шапкой столбцов. Между клубами линий нет:
        // строки разделяет зазор между цветными ячейками, а не черта.
        const Divider(height: 1),
        for (final club in clubs)
          _ClubRow(
            club: club,
            clubColumn: clubColumn,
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
  const _HeaderRow({required this.rounds, required this.clubColumn});

  final List<FantasyRoundShort> rounds;

  /// Ширина колонки клуба, общая со строками клубов.
  final double clubColumn;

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
            width: clubColumn,
            child: Text(
              l10n.standingsColumnClub,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
              style: style,
            ),
          ),
          for (final round in rounds)
            SizedBox(
              width: AppSizes.fixtureRoundColumn,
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
  const _ClubRow({
    required this.club,
    required this.opponents,
    required this.clubColumn,
  });

  final Team club;

  /// Ширина колонки клуба, общая с шапкой.
  final double clubColumn;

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
            width: clubColumn,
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
              width: AppSizes.fixtureRoundColumn,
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
