import 'package:flutter/material.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/score_text.dart';
import 'package:qfl/features/fantasy/data/club_battle.dart';

/// Ширина колонки со счётом встречи.
///
/// Считана по худшему случаю: трёхзначные средние с обеих сторон и разделитель
/// между ними.
const _scoreWidth = 72.0;

/// Встреча ЧУЖИХ клубов в туре — строкой, а не карточкой.
///
/// Остальных встреч в туре до семи, и каждая в размере своей превратила бы
/// экран в тот, на котором СВОЯ встреча теряется. Средние баллы здесь те же, а
/// число болельщиков опущено: оно отвечает на вопрос «по скольким людям это
/// посчитано», который человек задаёт про свой клуб.
///
/// Логотип идёт через `ClubLogo` — он знает про рубильник `club_logos_enabled`
/// (§5.2) и про монограмму, когда логотипа нет.
class ClubMeetingRow extends StatelessWidget {
  /// Создаёт строку встречи.
  const ClubMeetingRow({
    required this.meeting,
    required this.onTap,
    super.key,
  });

  /// Встреча, которую показывает строка.
  final BattleMeeting meeting;

  /// Открыть матч календаря.
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return InkWell(
      onTap: onTap,
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.sm,
        ),
        child: Row(
          children: [
            Expanded(child: _Club(side: meeting.home)),
            SizedBox(
              width: _scoreWidth,
              child: ScoreText(
                home: meeting.isCounted ? meeting.home.average : null,
                away: meeting.isCounted ? meeting.away.average : null,
                style: theme.textTheme.titleSmall,
              ),
            ),
            Expanded(child: _Club(side: meeting.away, isReversed: true)),
          ],
        ),
      ),
    );
  }
}

/// Логотип и название клуба; у гостей — зеркально, названием к центру.
class _Club extends StatelessWidget {
  const _Club({required this.side, this.isReversed = false});

  final BattleSide side;
  final bool isReversed;

  @override
  Widget build(BuildContext context) {
    final children = [
      ClubLogo(
        name: side.club.name,
        logoUrl: side.club.logoUrl,
        colorHex: side.club.primaryColor,
        size: AppSizes.clubLogoRow,
      ),
      const SizedBox(width: AppSpacing.sm),
      Expanded(
        child: Text(
          // Полное название, как на остальных экранах. `shortName` держит
          // ЛАТИНСКИЙ трёхбуквенный код источника («ATY», «AKT»), и в казахском
          // интерфейсе клубы читались бы латиницей — найдено на user-review
          // этапа 3. Длинное имя обрезается многоточием, это дешевле кода.
          side.club.name,
          maxLines: 1,
          overflow: TextOverflow.ellipsis,
          textAlign: isReversed ? TextAlign.end : TextAlign.start,
          style: Theme.of(context).textTheme.bodyMedium,
        ),
      ),
    ];

    return Row(children: isReversed ? children.reversed.toList() : children);
  }
}
