import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/fantasy/data/squad_draft.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/data/squad_problem_label.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Правка состава: что выделено на поле и что делать с жестами.
///
/// Отдельный объект, а не пять параметров поля: `null` вместо него — это и
/// есть режим чтения, и одна проверка на `null` честнее пяти согласованных
/// между собой флагов.
@immutable
class SquadEditing {
  /// Создаёт режим правки.
  const SquadEditing({
    required this.selectedId,
    required this.canSwap,
    required this.onTap,
    required this.onSwap,
  });

  /// Выбранный тапом игрок; `null` — не выбран никто.
  final int? selectedId;

  /// Можно ли менять местами этих двоих.
  final bool Function(int a, int b) canSwap;

  /// Тап по игроку: выбрать его или обменять с уже выбранным.
  final void Function(int playerId) onTap;

  /// Перетаскивание завершилось обменом двух игроков.
  final void Function(int a, int b) onSwap;
}

/// Поле состава: старт по амплуа и скамейка (§8).
///
/// Пустой состав рисуется тем же полем, а не отдельным экраном: у нового
/// пользователя это первое, что он видит, и «команда не собрана» на месте
/// поля показывает, ЧТО именно предстоит собрать, — тогда как отдельная
/// заглушка объясняла бы это словами вместо картинки.
class SquadField extends StatelessWidget {
  /// Создаёт поле по раскладке [layout].
  const SquadField({
    required this.layout,
    required this.isLocked,
    this.editing,
    this.problem,
    this.isSaveRefused = false,
    super.key,
  });

  /// Раскладка состава.
  final SquadLayout layout;

  /// Дедлайн тура прошёл: состав уже зафиксирован.
  final bool isLocked;

  /// Правка состава; `null` — поле только показывает.
  final SquadEditing? editing;

  /// Почему состав нельзя сохранить; `null` — можно.
  final SquadProblem? problem;

  /// Сохранение отклонено, а правки остались на экране.
  ///
  /// Не «есть несохранённое»: пока человек правит состав, о несохранённости
  /// говорит кнопка в шапке, и вторая плашка про то же была бы шумом.
  final bool isSaveRefused;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final problem = this.problem;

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
          _Notice(icon: Icons.lock_outline, text: l10n.fantasyRoundLocked)
        else if (layout.isInherited)
          _Notice(icon: Icons.history, text: l10n.fantasyInherited),
        // Отдельно от замка и вместе с ним: тур закрылся, пока человек правил
        // состав, и его правки на экране остались — сказать, что они не
        // сохранены, обязаны мы, а не он сам догадаться.
        if (isSaveRefused)
          _Notice(
            icon: Icons.sync_problem_outlined,
            text: l10n.fantasyUnsavedNotice,
            isAlert: true,
          ),
        if (problem != null)
          _Notice(
            icon: Icons.error_outline,
            text: problem.label(l10n),
            isAlert: true,
          ),
        SectionTitle(
          title: l10n.fantasyStartersTitle,
          trailing: l10n.fantasySquadCount(layout.filled, squadSize),
        ),
        if (layout.isEmpty)
          const _EmptySquad()
        else ...[
          for (final (position, players) in layout.starters)
            PositionRow(
              position: position,
              slots: [for (final player in players) _playerSlot(player)],
            ),
          const SizedBox(height: AppSpacing.lg),
          SectionTitle(title: l10n.fantasyBenchTitle),
          _BenchRow(players: layout.bench, slotOf: _playerSlot),
        ],
      ],
    );
  }

  /// Карточка игрока: в режиме правки её можно тащить и на неё можно ронять.
  Widget _playerSlot(SquadPlayer player, {int? benchOrder}) {
    final editing = this.editing;
    final id = player.player.id;
    Widget slot(SlotHighlight highlight) => SquadSlot(
      player: player,
      isCaptain: layout.captainId == id,
      isViceCaptain: layout.viceCaptainId == id,
      benchOrder: benchOrder,
      highlight: highlight,
      onTap: editing == null ? null : () => editing.onTap(id),
    );

    if (editing == null) return slot(SlotHighlight.none);
    return _EditableSlot(
      playerId: id,
      editing: editing,
      slot: (highlight) => slot(
        // Выделение тапом переживает подсветку цели: пока карточку тащат на
        // выбранную, она остаётся выбранной.
        editing.selectedId == id && highlight == SlotHighlight.none
            ? SlotHighlight.selected
            : highlight,
      ),
    );
  }
}

/// Карточка, которую можно перетащить и на которую можно уронить другую.
///
/// Перетаскивание — по длинному нажатию, а не по касанию: карточки лежат в
/// прокручиваемом списке, и жест, начинающийся сразу, отобрал бы у него
/// прокрутку. У длинного нажатия есть цена — его нет ни у скринридера, ни на
/// web-прогоне, — и поэтому та же перестановка делается двумя тапами
/// (решение kickoff этапа 4b).
class _EditableSlot extends StatelessWidget {
  const _EditableSlot({
    required this.playerId,
    required this.editing,
    required this.slot,
  });

  final int playerId;
  final SquadEditing editing;

  /// Чем нарисовать карточку в заданном состоянии подсветки.
  final Widget Function(SlotHighlight) slot;

  @override
  Widget build(BuildContext context) {
    final idle = slot(SlotHighlight.none);

    return DragTarget<int>(
      onWillAcceptWithDetails: (details) =>
          editing.canSwap(details.data, playerId),
      onAcceptWithDetails: (details) => editing.onSwap(details.data, playerId),
      builder: (context, candidates, rejected) => LongPressDraggable<int>(
        data: playerId,
        feedback: Material(color: Colors.transparent, child: idle),
        childWhenDragging: Opacity(opacity: 0.3, child: idle),
        child: candidates.isEmpty ? idle : slot(SlotHighlight.dropTarget),
      ),
    );
  }
}

/// Заголовок секции поля с необязательным счётчиком справа.
///
/// Публичный по той же причине, что и `PositionRow`: собранное поле и
/// собираемое (`AssemblyField`) пишут заголовок одинаково, и вторая копия
/// разошлась бы с первой в размере шрифта раньше, чем это заметили бы.
class SectionTitle extends StatelessWidget {
  /// Создаёт заголовок секции.
  const SectionTitle({required this.title, this.trailing, super.key});

  /// Текст заголовка.
  final String title;

  /// Счётчик справа; `null` — его нет.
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

/// Плашка над полем: наследование, закрытый тур, несохранённое, отказ схемы.
class _Notice extends StatelessWidget {
  const _Notice({required this.icon, required this.text, this.isAlert = false});

  final IconData icon;
  final String text;

  /// Плашка про непорядок, а не про состояние: другой цвет.
  final bool isAlert;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final background = isAlert
        ? theme.colorScheme.errorContainer
        : theme.colorScheme.secondaryContainer;
    final foreground = isAlert
        ? theme.colorScheme.onErrorContainer
        : theme.colorScheme.onSecondaryContainer;

    return Container(
      margin: const EdgeInsets.fromLTRB(
        AppSpacing.lg,
        0,
        AppSpacing.lg,
        AppSpacing.lg,
      ),
      padding: const EdgeInsets.all(AppSpacing.md),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      child: Row(
        children: [
          Icon(icon, size: 20, color: foreground),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: Text(
              text,
              style: theme.textTheme.bodySmall?.copyWith(color: foreground),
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
            PositionRow(
              position: position,
              slots: [
                for (var slot = 0; slot < count; slot++) const SquadSlot(),
              ],
            ),
        ],
      ),
    );
  }
}

/// Линия поля: подпись амплуа и места этой линии в ряд.
///
/// Общая для трёх видов поля — собранного состава, пустого и собираемого
/// (`AssemblyField`): линия и её подпись выглядят одинаково во всех трёх, а
/// различаются только карточки, поэтому их строит вызывающий.
class PositionRow extends StatelessWidget {
  /// Создаёт линию поля.
  const PositionRow({required this.position, required this.slots, super.key});

  /// Амплуа линии — её подпись.
  final PositionEnum position;

  /// Места линии: занятые карточками и свободные.
  final List<Widget> slots;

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
            children: slots,
          ),
        ],
      ),
    );
  }
}

/// Скамейка в порядке автозамен.
class _BenchRow extends StatelessWidget {
  const _BenchRow({required this.players, required this.slotOf});

  final List<SquadPlayer> players;

  /// Как нарисовать карточку запасного: в режиме правки её можно тащить.
  final Widget Function(SquadPlayer player, {int? benchOrder}) slotOf;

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
        for (final (index, player) in players.indexed)
          slotOf(player, benchOrder: index + 1),
        // Скамейка добирается пустыми местами до четырёх: неполный состав
        // виден как неполный, а не как скамейка из двух человек.
        for (var slot = players.length; slot < benchSize; slot++)
          const SquadSlot(),
      ],
    ),
  );
}

/// Чем выделена карточка на поле.
enum SlotHighlight {
  /// Обычная.
  none,

  /// Выбрана тапом и ждёт второго игрока, с кем поменяться.
  selected,

  /// На неё сейчас тащат другого игрока.
  dropTarget,
}

/// Место на поле: игрок или пустой слот.
class SquadSlot extends StatelessWidget {
  /// Создаёт место; без [player] — пустое.
  const SquadSlot({
    this.player,
    this.isCaptain = false,
    this.isViceCaptain = false,
    this.benchOrder,
    this.highlight = SlotHighlight.none,
    this.onTap,
    super.key,
  });

  /// Игрок на этом месте; `null` — место свободно.
  final SquadPlayer? player;

  /// На игроке повязка капитана.
  ///
  /// Признаком снаружи, а не флагом строки состава: в режиме правки повязка
  /// живёт в несохранённом составе, и `player.isCaptain` показывал бы ту,
  /// что лежит на сервере.
  final bool isCaptain;

  /// На игроке повязка вице-капитана.
  final bool isViceCaptain;

  /// Какой по счёту выйдет на замену (§4.1); `null` — игрок в старте.
  final int? benchOrder;

  /// Выделение карточки.
  final SlotHighlight highlight;

  /// Тап по карточке; `null` — правка недоступна, карточка не нажимается.
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final player = this.player;
    final benchOrder = this.benchOrder;
    final radius = BorderRadius.circular(AppRadius.sm);

    // `Material` + `InkWell`, а не `GestureDetector`, как во всех нажимаемых
    // местах приложения: отклик на касание, роль кнопки у скринридера и
    // системный звук нажатия приезжают вместе с ними, а голый жест не даёт
    // ничего из этого — и это главное касание экрана.
    return Material(
      color: player == null
          ? theme.colorScheme.surfaceContainerHighest
          : theme.colorScheme.surfaceContainer,
      borderRadius: radius,
      child: InkWell(
        onTap: onTap,
        borderRadius: radius,
        child: Container(
          width: 96,
          padding: const EdgeInsets.all(AppSpacing.sm),
          // Рамка рисуется ПОВЕРХ содержимого, а не под ним: карточка залита
          // непрозрачным цветом тех же габаритов, и фоновая рамка оказалась бы
          // под заливкой — то есть невидимой. Заодно она не ужимает содержимое,
          // как сделала бы рамка в `decoration`.
          foregroundDecoration: BoxDecoration(
            borderRadius: radius,
            border: switch (highlight) {
              SlotHighlight.none when player == null => Border.all(
                color: theme.colorScheme.outlineVariant,
              ),
              SlotHighlight.none => null,
              SlotHighlight.selected || SlotHighlight.dropTarget => Border.all(
                color: theme.colorScheme.primary,
                width: 2,
              ),
            },
          ),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (player == null)
                Text(
                  l10n.fantasySlotEmpty,
                  textAlign: TextAlign.center,
                  // Без перекраски: `labelSmall` уже покрашен во вторичный
                  // цвет в типографике.
                  style: theme.textTheme.labelSmall,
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
                if (isCaptain)
                  _Armband(
                    short: l10n.fantasyCaptainShort,
                    full: l10n.fantasyCaptain,
                  )
                else if (isViceCaptain)
                  _Armband(
                    short: l10n.fantasyViceCaptainShort,
                    full: l10n.fantasyViceCaptain,
                  ),
                if (benchOrder != null)
                  // Цифра на карточке, слово — скринридеру: «2» вслух не
                  // говорит ничего, а очередь автозамен — правило, а не
                  // украшение.
                  Semantics(
                    label: l10n.fantasyBenchOrderSemantics(benchOrder),
                    child: ExcludeSemantics(
                      child: Text(
                        '$benchOrder',
                        style: theme.textTheme.labelSmall,
                      ),
                    ),
                  ),
              ],
            ],
          ),
        ),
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
