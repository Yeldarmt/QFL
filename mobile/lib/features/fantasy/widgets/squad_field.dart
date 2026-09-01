import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Поле состава: старт по амплуа и скамейка (§8).
///
/// Пустой состав рисуется тем же полем, а не отдельным экраном: у нового
/// пользователя это первое, что он видит, и «команда не собрана» на месте
/// поля показывает, ЧТО именно предстоит собрать, — тогда как отдельная
/// заглушка объясняла бы это словами вместо картинки.
class SquadField extends StatelessWidget {
  /// Создаёт поле по раскладке [layout].
  const SquadField({required this.layout, required this.isLocked, super.key});

  /// Раскладка состава.
  final SquadLayout layout;

  /// Дедлайн тура прошёл: состав уже зафиксирован.
  final bool isLocked;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return ListView(
      // Пустой состав помещается в экран целиком, и без этой физики список не
      // прокручивался бы вовсе — а `RefreshIndicator` слушает именно прокрутку,
      // то есть обновление жестом не работало бы ровно там, где оно нужнее
      // всего: у только что заведённой команды.
      physics: const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.symmetric(vertical: AppSpacing.lg),
      children: [
        // Замок важнее наследования, и это не приоритет показа, а
        // правдивость: плашка наследования обещает «если не менять, останется
        // так» — после дедлайна менять уже нечего, и обещание становится
        // неправдой ровно в тот момент, когда человек на него смотрит.
        if (isLocked)
          const _Notice(icon: Icons.lock_outline, locked: true)
        else if (layout.isInherited)
          const _Notice(icon: Icons.history, locked: false),
        _SectionTitle(
          title: l10n.fantasyStartersTitle,
          trailing: l10n.fantasySquadCount(layout.filled, squadSize),
        ),
        if (layout.isEmpty)
          const _EmptySquad()
        else ...[
          for (final (position, players) in layout.starters)
            _PositionRow(position: position, players: players),
          const SizedBox(height: AppSpacing.lg),
          _SectionTitle(title: l10n.fantasyBenchTitle),
          _BenchRow(players: layout.bench),
        ],
      ],
    );
  }
}

/// Заголовок секции поля с необязательным счётчиком справа.
class _SectionTitle extends StatelessWidget {
  const _SectionTitle({required this.title, this.trailing});

  final String title;
  final String? trailing;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final trailing = this.trailing;

    return Padding(
      padding: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        AppSpacing.sm,
        AppSpacing.lg,
        0,
      ),
      child: Row(
        children: [
          Expanded(child: Text(title, style: theme.textTheme.titleSmall)),
          if (trailing != null)
            Text(
              trailing,
              style: theme.textTheme.labelMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
        ],
      ),
    );
  }
}

/// Плашка над полем: состав перешёл из прошлого тура или тур уже закрыт.
class _Notice extends StatelessWidget {
  const _Notice({required this.icon, required this.locked});

  final IconData icon;
  final bool locked;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Container(
      margin: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        0,
        AppSpacing.lg,
        AppSpacing.lg,
      ),
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: theme.colorScheme.secondaryContainer,
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: Row(
        children: [
          Icon(icon, size: 20, color: theme.colorScheme.onSecondaryContainer),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: Text(
              locked ? l10n.fantasyRoundLocked : l10n.fantasyInherited,
              style: theme.textTheme.bodySmall?.copyWith(
                color: theme.colorScheme.onSecondaryContainer,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

/// Поле без игроков: из чего состав собирается.
class _EmptySquad extends StatelessWidget {
  const _EmptySquad();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        children: [
          Text(
            l10n.fantasySquadEmptyTitle,
            style: theme.textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(
            l10n.fantasySquadEmptyBody,
            textAlign: TextAlign.center,
            // Без перекраски: `StatusView` — общее пустое состояние
            // приложения — рисует пояснение обычным `bodySmall`, и два пустых
            // экрана в двух тапах друг от друга не должны различаться цветом.
            style: theme.textTheme.bodySmall,
          ),
          const SizedBox(height: AppSpacing.lg),
          // Места показываются по составу (2-5-5-3), а не по стартовой схеме:
          // схему выбирают вместе с игроками, а размер состава задан §4.1 и
          // известен до первого выбора.
          for (final (position, count) in squadScheme)
            _PositionRow(
              position: position,
              players: const [],
              emptySlots: count,
            ),
        ],
      ),
    );
  }
}

/// Линия поля: все игроки одного амплуа в ряд.
class _PositionRow extends StatelessWidget {
  const _PositionRow({
    required this.position,
    required this.players,
    this.emptySlots = 0,
  });

  final PositionEnum position;
  final List<SquadPlayer> players;
  final int emptySlots;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.symmetric(
        horizontal: AppSpacing.lg,
        vertical: AppSpacing.sm,
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            position.label(AppL10n.of(context)),
            // `labelMedium`, как подзаголовок амплуа в составах матча
            // (`match_lineups.dart`, `_GroupTitle`): строка одна и та же
            // (`position.label`) и роль одна и та же — размер обязан
            // совпадать.
            style: theme.textTheme.labelMedium?.copyWith(
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
          const SizedBox(height: AppSpacing.sm),
          Wrap(
            spacing: AppSpacing.sm,
            runSpacing: AppSpacing.sm,
            children: [
              for (final player in players) SquadSlot(player: player),
              for (var slot = 0; slot < emptySlots; slot++) const SquadSlot(),
            ],
          ),
        ],
      ),
    );
  }
}

/// Скамейка в порядке автозамен.
class _BenchRow extends StatelessWidget {
  const _BenchRow({required this.players});

  final List<SquadPlayer> players;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(
      horizontal: AppSpacing.lg,
      vertical: AppSpacing.sm,
    ),
    child: Wrap(
      spacing: AppSpacing.sm,
      runSpacing: AppSpacing.sm,
      children: [
        for (final player in players) SquadSlot(player: player),
        // Скамейка добирается пустыми местами до четырёх: неполный состав
        // виден как неполный, а не как скамейка из двух человек.
        for (var slot = players.length; slot < benchSize; slot++)
          const SquadSlot(),
      ],
    ),
  );
}

/// Место на поле: игрок или пустой слот.
class SquadSlot extends StatelessWidget {
  /// Создаёт место; без [player] — пустое.
  const SquadSlot({this.player, super.key});

  /// Игрок на этом месте; `null` — место свободно.
  final SquadPlayer? player;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final player = this.player;

    return Container(
      width: 96,
      padding: const EdgeInsets.all(AppSpacing.sm),
      decoration: BoxDecoration(
        color: player == null
            ? theme.colorScheme.surfaceContainerHighest
            : theme.colorScheme.surfaceContainer,
        borderRadius: BorderRadius.circular(AppRadius.sm),
        border: player == null
            ? Border.all(color: theme.colorScheme.outlineVariant)
            : null,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (player == null)
            Text(
              l10n.fantasySlotEmpty,
              textAlign: TextAlign.center,
              style: theme.textTheme.labelSmall?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            )
          else ...[
            Text(
              // Фамилия, а не полное имя: карточка узкая, а различает
              // игроков именно она (`PlayerShort.lastName`).
              player.player.lastName,
              textAlign: TextAlign.center,
              maxLines: 2,
              overflow: TextOverflow.ellipsis,
              style: theme.textTheme.labelMedium,
            ),
            if (player.isCaptain ?? false)
              _Armband(
                short: l10n.fantasyCaptainShort,
                full: l10n.fantasyCaptain,
              )
            else if (player.isViceCaptain ?? false)
              _Armband(
                short: l10n.fantasyViceCaptainShort,
                full: l10n.fantasyViceCaptain,
              ),
          ],
        ],
      ),
    );
  }
}

/// Повязка капитана или вице-капитана.
///
/// Буква на карточке, слово — скринридеру: «К» вслух не сообщает ничего.
class _Armband extends StatelessWidget {
  const _Armband({required this.short, required this.full});

  final String short;
  final String full;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Padding(
      padding: const EdgeInsets.only(top: AppSpacing.xs),
      child: Semantics(
        label: full,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.xs),
          decoration: BoxDecoration(
            color: theme.colorScheme.primary,
            borderRadius: BorderRadius.circular(AppRadius.sm),
          ),
          child: ExcludeSemantics(
            child: Text(
              short,
              style: theme.textTheme.labelSmall?.copyWith(
                color: theme.colorScheme.onPrimary,
              ),
            ),
          ),
        ),
      ),
    );
  }
}
