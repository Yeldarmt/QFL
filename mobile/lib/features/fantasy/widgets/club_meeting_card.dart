import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/result_badge.dart';
import 'package:qfl/core/widgets/score_text.dart';
import 'package:qfl/features/fantasy/data/club_battle.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Встреча своего клуба в туре — главное на экране битвы (неделя 12).
///
/// Крупно, в отличие от остальных встреч тура: экран открывается ради неё, и
/// человеку здесь нужны не только средние баллы, но и то, по скольким
/// болельщикам они посчитаны, — вопрос «а нас-то сколько играло» возникает
/// первым (`ClubSide` контракта объясняет, почему `fans` едет рядом со
/// средним).
///
/// Почему встреча не состоялась, сказано словами и числом: «встреча не
/// состоялась» человек не принимает, а «нужно пять болельщиков» — принимает.
/// Порог для этого и отдаётся клиенту (`RoundBattle.threshold`).
///
/// Раскладка — шапки матча (`match_header.dart`): клуб слева, клуб справа,
/// счёт посередине одной строкой из ARB. Это и есть тот же самый матч
/// календаря, и две разные раскладки для одной пары клубов читались бы как
/// разные события.
class ClubMeetingCard extends StatelessWidget {
  /// Создаёт карточку встречи.
  const ClubMeetingCard({
    required this.meeting,
    required this.myClub,
    required this.threshold,
    required this.onMatchTap,
    required this.onClubTap,
    super.key,
  });

  /// Встреча, которую показывает карточка.
  final BattleMeeting meeting;

  /// Клуб, глазами которого читается исход.
  final int myClub;

  /// Сколько сыгравших болельщиков нужно клубу для встречи.
  final int threshold;

  /// Открыть матч календаря, в котором клубы встретились по-настоящему.
  final VoidCallback onMatchTap;

  /// Открыть клуб стороны.
  ///
  /// Клуб здесь нажимается, как и в шапке матча, и как строка таблицы серии
  /// прямо под карточкой: три места показывают один и тот же клуб, и молчащий
  /// из них выглядел бы сломанным (находка ds-parity этапа 3).
  final ValueChanged<int> onClubTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final explanation = _explanation(l10n);

    return Card(
      margin: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.xs,
      ),
      child: Padding(
        padding: const EdgeInsets.all(AppSpacing.lg),
        child: Column(
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: _Side(
                    side: meeting.home,
                    isMine: _isMine(meeting.home),
                    onTap: () => onClubTap(meeting.home.club.id),
                  ),
                ),
                _Score(meeting: meeting, myClub: myClub),
                Expanded(
                  child: _Side(
                    side: meeting.away,
                    isMine: _isMine(meeting.away),
                    onTap: () => onClubTap(meeting.away.club.id),
                  ),
                ),
              ],
            ),
            if (explanation != null) ...[
              const SizedBox(height: AppSpacing.md),
              Text(
                explanation,
                textAlign: TextAlign.center,
                style: theme.textTheme.bodySmall?.copyWith(
                  color: theme.colorScheme.onSurfaceVariant,
                ),
              ),
            ],
            const SizedBox(height: AppSpacing.sm),
            TextButton(
              onPressed: onMatchTap,
              child: Text(l10n.clubBattleOpenMatch),
            ),
          ],
        ),
      ),
    );
  }

  bool _isMine(BattleSide side) => side.club.id == myClub;

  /// Почему считать нечего; `null` — встреча состоялась.
  String? _explanation(AppL10n l10n) => switch (meeting.outcome) {
    OutcomeEnum.upcoming => l10n.clubBattleUpcoming,
    OutcomeEnum.skipped => l10n.clubBattleSkipped(threshold),
    // Незнакомый клиенту исход объясняется тем же текстом, что и несыгранный
    // тур: чисел в таком ответе всё равно нет, а молчание оставило бы прочерк
    // без причины.
    OutcomeEnum.$unknown => l10n.clubBattleUpcoming,
    OutcomeEnum.home || OutcomeEnum.away || OutcomeEnum.draw => null,
  };
}

/// Одна сторона встречи: клуб, число болельщиков и знак исхода у своего.
class _Side extends StatelessWidget {
  const _Side({
    required this.side,
    required this.isMine,
    required this.onTap,
  });

  final BattleSide side;
  final bool isMine;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(AppRadius.sm),
      child: Column(
        children: [
        ClubLogo(
          name: side.club.name,
          logoUrl: side.club.logoUrl,
          colorHex: side.club.primaryColor,
        ),
        const SizedBox(height: AppSpacing.sm),
        Text(
          side.club.name,
          maxLines: 2,
          textAlign: TextAlign.center,
          overflow: TextOverflow.ellipsis,
          style: isMine
              ? theme.textTheme.titleSmall
              : theme.textTheme.bodyMedium,
        ),
        const SizedBox(height: AppSpacing.xs),
          Text(
            l10n.clubBattleFans(side.fans),
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
        ],
      ),
    );
  }
}

/// Средние баллы сторон и знак исхода своего клуба под ними.
class _Score extends StatelessWidget {
  const _Score({required this.meeting, required this.myClub});

  final BattleMeeting meeting;
  final int myClub;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final result = meeting.resultFor(myClub);

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
      child: Column(
        children: [
          ScoreText(
            // Средние несостоявшейся встречи в счёт не идут: `isCounted`
            // объясняет, почему они вообще приезжают непустыми.
            home: meeting.isCounted ? meeting.home.average : null,
            away: meeting.isCounted ? meeting.away.average : null,
            style: theme.textTheme.headlineSmall,
          ),
          if (result case final result?) ...[
            const SizedBox(height: AppSpacing.xs),
            ResultBadge(result: result),
          ],
        ],
      ),
    );
  }
}
