import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_colors.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/matches/data/match_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Таймлайн матча: события по минутам с именами игроков (§2.1).
///
/// Сторона события показана отступом: события хозяев прижаты влево, гостей —
/// вправо. Цветом команды это не показывается — `home_kit_color` у одного из
/// клубов сезона `#191819`, и на графитовом фоне такая метка невидима.
class MatchTimeline extends StatelessWidget {
  /// Создаёт таймлайн.
  const MatchTimeline({required this.events, super.key});

  /// События матча с разрешёнными именами.
  final List<TimelineEvent> events;

  @override
  Widget build(BuildContext context) => Column(
        children: [
          for (final entry in events) _TimelineRow(entry: entry),
        ],
      );
}

class _TimelineRow extends StatelessWidget {
  const _TimelineRow({required this.entry});

  final TimelineEvent entry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final isHome = entry.side == MatchSide.home;

    return Padding(
      padding: EdgeInsets.only(
        left: isHome ? AppSpacing.lg : AppSpacing.xxl,
        right: isHome ? AppSpacing.xxl : AppSpacing.lg,
        top: AppSpacing.sm,
        bottom: AppSpacing.sm,
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        textDirection: isHome ? TextDirection.ltr : TextDirection.rtl,
        children: [
          SizedBox(
            width: AppSpacing.xxl,
            child: Text(
              l10n.matchMinute(entry.event.minute),
              textAlign: isHome ? TextAlign.start : TextAlign.end,
              style: theme.textTheme.labelMedium
                  ?.copyWith(color: theme.colorScheme.onSurfaceVariant),
            ),
          ),
          const SizedBox(width: AppSpacing.sm),
          // Тип события написан словами строкой ниже, поэтому значок
          // остаётся украшением и подписи для скринридера не несёт.
          Icon(
            _iconOf(entry.event.eventType),
            size: AppSpacing.lg,
            color: _colorOf(entry.event.eventType, theme.colorScheme),
          ),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: _EventBody(entry: entry, isHome: isHome),
          ),
        ],
      ),
    );
  }
}

/// Текст события: кто, что сделал и с кем.
class _EventBody extends StatelessWidget {
  const _EventBody({required this.entry, required this.isHome});

  final TimelineEvent entry;
  final bool isHome;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final isVoided = entry.event.isVoided ?? false;
    final assist = entry.assist;
    final substituteIn = entry.substituteIn;

    return Column(
      crossAxisAlignment:
          isHome ? CrossAxisAlignment.start : CrossAxisAlignment.end,
      children: [
        Text(
          entry.event.eventType.label(l10n),
          textAlign: isHome ? TextAlign.start : TextAlign.end,
          style: theme.textTheme.labelMedium
              ?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        ),
        // Замена показывается двумя строками — ушедший и вышедший, — а не
        // одним именем: §2.1 требует, чтобы выход на замену был виден, и
        // одна строка про это молчит.
        _PlayerLine(
          player: entry.player,
          isHome: isHome,
          isVoided: isVoided,
          leaving: substituteIn != null,
        ),
        if (substituteIn != null)
          _PlayerLine(
            player: substituteIn,
            isHome: isHome,
            isVoided: isVoided,
            entering: true,
          ),
        if (assist != null)
          Text(
            l10n.eventAssist(assist.name),
            textAlign: isHome ? TextAlign.start : TextAlign.end,
            style: theme.textTheme.bodySmall
                ?.copyWith(color: theme.colorScheme.onSurfaceVariant),
          ),
        // Отменённое после VAR событие не убирается из ленты, а подписывается
        // (§4.3): пользователь должен понимать, почему счёт не изменился.
        if (isVoided)
          Text(
            l10n.eventVoided,
            textAlign: isHome ? TextAlign.start : TextAlign.end,
            style: theme.textTheme.labelSmall
                ?.copyWith(color: theme.colorScheme.error),
          ),
      ],
    );
  }
}

/// Имя игрока в событии — вход в его карточку (§2.3).
///
/// Игрока может не оказаться в справочнике матча: события резолвятся мимо
/// заявки (`apps/matches/services.match_participants` покрывает и такие, но
/// гарантией это не является, решение этапа 1). Тогда показывается прочерк, а
/// не пустое место — иначе строка события выглядит обрезанной.
class _PlayerLine extends StatelessWidget {
  const _PlayerLine({
    required this.player,
    required this.isHome,
    required this.isVoided,
    this.entering = false,
    this.leaving = false,
  });

  final PlayerShort? player;
  final bool isHome;
  final bool isVoided;
  final bool entering;
  final bool leaving;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final player = this.player;
    final style = theme.textTheme.titleSmall?.copyWith(
      decoration: isVoided ? TextDecoration.lineThrough : null,
      color: isVoided ? theme.colorScheme.onSurfaceVariant : null,
    );

    final name = Text(
      player?.name ?? l10n.valueMissing,
      textAlign: isHome ? TextAlign.start : TextAlign.end,
      style: style,
    );

    final row = Row(
      mainAxisSize: MainAxisSize.min,
      textDirection: isHome ? TextDirection.ltr : TextDirection.rtl,
      children: [
        if (entering || leaving)
          Padding(
            padding: const EdgeInsets.only(right: AppSpacing.xs),
            child: Icon(
              entering ? Icons.arrow_downward : Icons.arrow_upward,
              size: AppSpacing.md,
              semanticLabel:
                  entering ? l10n.substitutionIn : l10n.substitutionOut,
              color: entering
                  ? theme.colorScheme.primary
                  : theme.colorScheme.onSurfaceVariant,
            ),
          ),
        Flexible(child: name),
      ],
    );

    return player == null
        ? row
        : InkWell(
            onTap: () => context.push(AppRoutes.player(player.id)),
            child: row,
          );
  }
}

/// Цвет значка события.
///
/// Карточки красятся своими цветами, потому что именно цвет их и различает:
/// жёлтая и красная нарисованы одним прямоугольником, и одинаково серыми они
/// стали бы неотличимы.
Color _colorOf(EventTypeEnum type, ColorScheme scheme) => switch (type) {
      EventTypeEnum.yellowCard || EventTypeEnum.secondYellow =>
        AppColors.yellowCard,
      EventTypeEnum.redCard => scheme.error,
      _ => scheme.onSurfaceVariant,
    };

IconData _iconOf(EventTypeEnum type) => switch (type) {
      EventTypeEnum.goal ||
      EventTypeEnum.penaltyGoal =>
        Icons.sports_soccer,
      EventTypeEnum.ownGoal => Icons.sports_soccer_outlined,
      EventTypeEnum.penaltyMissed => Icons.block,
      EventTypeEnum.yellowCard ||
      EventTypeEnum.secondYellow ||
      EventTypeEnum.redCard =>
        Icons.rectangle,
      EventTypeEnum.substitution => Icons.swap_horiz,
      EventTypeEnum.$unknown => Icons.circle_outlined,
    };
