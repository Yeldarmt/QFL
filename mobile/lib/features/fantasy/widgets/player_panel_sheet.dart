import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/notice_card.dart';
import 'package:qfl/core/widgets/player_avatar.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/fantasy/data/player_calendar.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/features/fantasy/widgets/player_facts.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Что можно сделать с игроком из его панели.
///
/// Объектом, а не набором параметров: `null` вместо него — это и есть панель
/// только для чтения (закрытый тур), и одна проверка на `null` честнее пяти
/// согласованных между собой флагов. Тот же приём, что у `SquadEditing`.
///
/// Наборов два, по экранам, и это не удобство вызова, а разные действия над
/// одним игроком (решение kickoff этапа 1 недели 11). На «Моей команде» его
/// можно сделать капитаном и переставить со скамейки, но НЕЛЬЗЯ заменить:
/// трансфер уехал на свой экран целиком, и панель оттуда только ведёт туда.
/// На экране трансферов — наоборот: замена есть, повязок и перестановок нет,
/// их место — расстановка, а не покупка.
@immutable
class PlayerPanelActions {
  /// Действия на «Моей команде»: повязки, обмен местами, уход в трансферы.
  const PlayerPanelActions.squad({
    required this.isStarter,
    required VoidCallback this.onCaptain,
    required VoidCallback this.onViceCaptain,
    required VoidCallback this.onSwap,
    required VoidCallback this.onTransfers,
  }) : onReplace = null;

  /// Действия на экране трансферов: только замена игрока.
  const PlayerPanelActions.transfers({required VoidCallback this.onReplace})
    : isStarter = false,
      onCaptain = null,
      onViceCaptain = null,
      onSwap = null,
      onTransfers = null;

  /// Игрок в стартовом составе: повязку можно дать только ему (§4.1).
  ///
  /// На экране трансферов всегда ложь и ни на что не влияет: повязок там нет
  /// вовсе, а место в старте решается расстановкой на «Моей команде».
  final bool isStarter;

  /// Назначить капитаном; `null` — экран повязок не раздаёт.
  final VoidCallback? onCaptain;

  /// Назначить вице-капитаном; `null` — экран повязок не раздаёт.
  final VoidCallback? onViceCaptain;

  /// Поменять местами с другим игроком состава — старт ↔ скамейка (§4.1).
  ///
  /// Панель только НАЧИНАЕТ обмен: второго выбирают на поле, потому что
  /// выбирают его глазами — по амплуа и месту в линии, а не по фамилии в
  /// списке. `null` — экран перестановок не делает.
  final VoidCallback? onSwap;

  /// Заменить его игроком из прайс-листа — трансфер (§4.1); `null` — экран
  /// трансферов не делает.
  final VoidCallback? onReplace;

  /// Уйти на экран трансферов, чтобы заменить его там; `null` — мы уже там.
  final VoidCallback? onTransfers;
}

/// Открывает панель игрока поверх поля состава (§4.1, снимок `17.17.47.jpg`).
///
/// Панель заменила полосу действий (гейт 3 недели 10): на полосе помещались
/// фамилия и три кнопки, а решение о повязке принимается по цене, форме и
/// календарю — тому, чего на полосе не было вовсе и за чем приходилось уходить
/// с экрана.
///
/// [actions] — `null` на закрытом туре: панель открывается и тогда, но
/// показывает одни факты (решение 3 kickoff этапа 4 недели 10). После дедлайна
/// они нужнее всего — по ним выбирают состав следующего тура.
///
/// [onProfile] — уход на экран игрока, и он отдельно от [actions]: это не
/// правка состава, а чтение, и на закрытом туре он остаётся. Навигацию делает
/// ВЫЗЫВАЮЩИЙ, а не панель: её собственный контекст в этот момент уже
/// разбирается вместе с закрывшимся листом, и опираться на то, что разборка не
/// успела дойти до него, значило бы держать переход на тайминге анимации.
Future<void> showPlayerPanel(
  BuildContext context, {
  required SquadPlayer player,
  required VoidCallback onProfile,
  PlayerPanelActions? actions,
}) => showModalBottomSheet<void>(
  context: context,
  isScrollControlled: true,
  useSafeArea: true,
  builder: (context) =>
      _PlayerPanel(player: player, onProfile: onProfile, actions: actions),
);

class _PlayerPanel extends ConsumerWidget {
  const _PlayerPanel({
    required this.player,
    required this.onProfile,
    this.actions,
  });

  final SquadPlayer player;
  final VoidCallback onProfile;
  final PlayerPanelActions? actions;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);
    final id = player.player.id;
    // Всё, что панель показывает, экран уже загрузил: прайс-лист серии он
    // держит ради бюджета и лимита клубов, туры с парами — ради соперника на
    // карточке. Второго запроса ради панели поэтому нет (решение 1 kickoff
    // этапа 4 недели 10), и открывается она мгновенно даже на слабой сети.
    final price = ref.watch(priceCatalogProvider)[id];
    final calendar = ref.watch(
      playerCalendarProvider(
        PlayerCalendarKey(playerId: id, clubId: player.club?.id),
      ),
    );
    final injuriesSupported = ref
        .watch(fantasySeriesProvider)
        .value
        ?.value
        .injuriesSupported;

    return DraggableScrollableSheet(
      // Панель не на весь экран, в отличие от листа выбора: под ней остаётся
      // видно поле, с которого её открыли, — иначе повязка выдавалась бы
      // вслепую, без состава перед глазами.
      expand: false,
      initialChildSize: 0.75,
      maxChildSize: 0.95,
      builder: (context, controller) => ListView(
        controller: controller,
        padding: const EdgeInsets.only(bottom: AppSpacing.lg),
        children: [
          _Head(player: player, price: price),
          if (price != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.lg,
                0,
                AppSpacing.lg,
                AppSpacing.sm,
              ),
              child: PlayerMetrics(price: price),
            ),
          _Actions(onProfile: onProfile, actions: actions),
          // Сведений о готовности нет — панель говорит это, а не молчит
          // (правило недели 8). Молчание, прочитанное как здоровье, стоит
          // пользователю очков тура; строкой на одного игрока, а не плашкой на
          // список, — здесь игрок ровно один.
          if (price?.availability == null)
            NoticeCard(
              margin: const EdgeInsets.symmetric(
                horizontal: AppSpacing.lg,
                vertical: AppSpacing.sm,
              ),
              child: Row(
                spacing: AppSpacing.sm,
                children: [
                  const Icon(Icons.help_outline),
                  Expanded(
                    child: Text(
                      injuriesSupported == false
                          ? l10n.fantasyPickInjuriesUnknown
                          : l10n.fantasyPanelAvailabilityUnknown,
                    ),
                  ),
                ],
              ),
            ),
          _Calendar(
            title: l10n.fantasyPanelFormTitle,
            rounds: calendar.form,
            empty: l10n.fantasyPanelNoForm,
            showPoints: true,
          ),
          _Calendar(
            title: l10n.fantasyPanelFixturesTitle,
            rounds: calendar.fixtures,
            empty: l10n.fantasyPanelNoFixtures,
            showPoints: false,
          ),
          // Прайс-листа нет — нет ни цены, ни показателей, ни статистики: так
          // выглядит панель, открытая до того, как серия доехала. Сказать об
          // этом надо словами, иначе панель читается как «игрок, о котором
          // ничего не известно».
          if (price == null)
            Padding(
              padding: const EdgeInsets.all(AppSpacing.lg),
              child: Text(l10n.fantasyPanelNoSeriesData),
            )
          else
            PlayerFacts(price: price),
        ],
      ),
    );
  }
}

/// Шапка панели: фото, имя, амплуа с клубом и цена.
///
/// Фото — строчного размера (`photo_url_avatar`), а не портрет во всю ширину,
/// как на снимке FPL: крупного варианта контракт состава не несёт вовсе
/// (`PlayerShort`), и ради портрета пришлось бы либо возить ссылку в каждой из
/// пятисот строк прайс-листа, либо ходить за профилем на каждый тап. Решение 2
/// kickoff этапа 4 недели 10: фото здесь — знак при имени. Кому нужен портрет,
/// уходит в полный профиль кнопкой ниже.
class _Head extends StatelessWidget {
  const _Head({required this.player, this.price});

  final SquadPlayer player;
  final PlayerPrice? price;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final club = player.club;
    final price = this.price;

    return Padding(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Row(
        spacing: AppSpacing.md,
        children: [
          PlayerAvatar(
            photoUrl: player.player.photoUrlAvatar,
            size: AppSizes.playerAvatarPanel,
          ),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                // Имя игрока — заголовок листа и для скринридера, как в
                // листе фишек и в прайс-листе: без пометки экран для него —
                // сплошной список без структуры.
                Semantics(
                  header: true,
                  child: Text(
                    player.player.name,
                    style: theme.textTheme.titleMedium,
                  ),
                ),
                // Амплуа и клуб одной строкой: порознь они заняли бы две, а
                // читаются вместе — «нападающий Кайрата».
                Text(
                  club == null
                      ? player.player.position.label(l10n)
                      : l10n.fantasyPanelSubtitle(
                          player.player.position.label(l10n),
                          club.name,
                        ),
                  style: theme.textTheme.bodySmall,
                ),
              ],
            ),
          ),
          if (price != null)
            Semantics(
              label: l10n.fantasyPanelPriceLabel,
              value: Money.parse(price.price).format(l10n.localeName),
              excludeSemantics: true,
              child: Text(
                Money.parse(price.price).format(l10n.localeName),
                style: theme.textTheme.titleMedium,
              ),
            ),
        ],
      ),
    );
  }
}

/// Действия панели: повязки, обмен местами, трансфер и полный профиль.
///
/// Выше фактов, а не под ними, в отличие от снимка FPL: панель открывают,
/// чтобы что-то сделать, и кнопка, до которой надо прокрутить график и таблицу
/// сезона, стоила бы жеста на каждую повязку. Факты при этом видны сразу —
/// цена и показатели стоят в шапке над кнопками.
class _Actions extends StatelessWidget {
  const _Actions({required this.onProfile, this.actions});

  /// Уход на экран игрока — единственное действие, переживающее закрытый тур.
  final VoidCallback onProfile;

  final PlayerPanelActions? actions;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final actions = this.actions;

    /// Действие закрывает панель: состав меняется под ней, и оставленная
    /// открытой панель показывала бы игрока в роли, которой у него уже нет.
    VoidCallback close(VoidCallback action) => () {
      Navigator.of(context).pop();
      action();
    };

    final profile = TextButton(
      onPressed: close(onProfile),
      child: Text(l10n.fantasyPanelFullProfile),
    );

    if (actions == null) {
      // Тур закрыт: правки ушли, чтение осталось. Замок объясняет, почему
      // кнопок правки нет, — панель без них и без объяснения читалась бы как
      // поломка, а профиль после дедлайна нужен не меньше, чем до него.
      return Padding(
        padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            NoticeCard(
              margin: const EdgeInsets.symmetric(vertical: AppSpacing.sm),
              child: Row(
                spacing: AppSpacing.sm,
                children: [
                  const Icon(Icons.lock_outline),
                  Expanded(child: Text(l10n.fantasyRoundLocked)),
                ],
              ),
            ),
            profile,
          ],
        ),
      );
    }

    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          // Почему кнопки повязок недоступны, сказано словами: недоступная
          // кнопка без объяснения читается как поломка, а не как правило.
          // Экрана трансферов это не касается — там повязок нет вовсе, и
          // объяснять нечего.
          if (actions.onCaptain != null && !actions.isStarter)
            Text(
              l10n.fantasyCaptainFromStarters,
              style: Theme.of(context).textTheme.bodySmall,
            ),
          Wrap(
            spacing: AppSpacing.sm,
            children: [
              if (actions.onCaptain case final onCaptain?)
                TextButton(
                  onPressed: actions.isStarter ? close(onCaptain) : null,
                  child: Text(l10n.fantasyMakeCaptain),
                ),
              if (actions.onViceCaptain case final onViceCaptain?)
                TextButton(
                  onPressed: actions.isStarter ? close(onViceCaptain) : null,
                  child: Text(l10n.fantasyMakeViceCaptain),
                ),
              // Обмен местами и трансфер — разные действия, и подписи у них
              // разные во всех трёх локалях: «поменять местами» переставляет
              // своих, «заменить» приводит чужого за деньги.
              if (actions.onSwap case final onSwap?)
                TextButton(
                  onPressed: close(onSwap),
                  child: Text(l10n.fantasyPanelSwapPlaces),
                ),
              if (actions.onReplace case final onReplace?)
                TextButton(
                  onPressed: close(onReplace),
                  child: Text(l10n.fantasyReplacePlayer),
                ),
              // Не «заменить», а «перейти к трансферам»: кнопка уводит на
              // соседний экран, и пообещать ею действие значило бы соврать о
              // том, что случится по нажатию.
              if (actions.onTransfers case final onTransfers?)
                TextButton(
                  onPressed: close(onTransfers),
                  child: Text(l10n.fantasyPanelGoToTransfers),
                ),
              profile,
            ],
          ),
        ],
      ),
    );
  }
}

/// Раздел календаря: прошедшие туры с очками или ближайшие матчи.
class _Calendar extends StatelessWidget {
  const _Calendar({
    required this.title,
    required this.rounds,
    required this.empty,
    required this.showPoints,
  });

  final String title;
  final List<CalendarRound> rounds;

  /// Что сказать, когда туров нет: пустой список под заголовком читается как
  /// незагрузившийся, а не как «их нет».
  final String empty;

  /// Показывать ли очки за тур: у будущих матчей их нет и быть не может.
  final bool showPoints;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.stretch,
    children: [
      SectionTitle(title: title),
      if (rounds.isEmpty)
        Padding(
          padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.lg,
            vertical: AppSpacing.xs,
          ),
          child: Text(empty),
        )
      else
        for (final round in rounds)
          _CalendarRow(round: round, showPoints: showPoints),
    ],
  );
}

/// Строка календаря: тур, соперник и очки за него.
class _CalendarRow extends StatelessWidget {
  const _CalendarRow({required this.round, required this.showPoints});

  final CalendarRound round;
  final bool showPoints;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final points = round.points;

    // Одним узлом для скринридера: номер тура, соперник и очки — одно
    // утверждение, а не три касания подряд.
    return MergeSemantics(
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.xs,
        ),
        child: Row(
          spacing: AppSpacing.sm,
          children: [
            Text(
              l10n.roundLabel(round.number),
              style: theme.textTheme.labelMedium,
            ),
            Expanded(
              child: round.opponents.isEmpty
                  // Пусто — и «у клуба в туре матча нет», и «справочник клубов
                  // ещё не доехал». Оба случая говорят одно: подписать нечем.
                  ? Text(
                      l10n.fantasyPanelNoMatch,
                      style: theme.textTheme.bodySmall,
                    )
                  : Wrap(
                      spacing: AppSpacing.sm,
                      children: [
                        for (final opponent in round.opponents)
                          OpponentLabel(
                            opponent: opponent,
                            style: theme.textTheme.bodyMedium,
                          ),
                      ],
                    ),
            ),
            if (showPoints)
              Semantics(
                label: l10n.fantasyPickPointsLabel,
                value: points == null
                    ? l10n.valueMissing
                    : plainPoints(points, l10n.localeName),
                excludeSemantics: true,
                child: Text(
                  // Прочерк, а не ноль: «не играл» и «сыграл и не заработал» —
                  // разные утверждения, и контракт различает их намеренно.
                  points == null
                      ? l10n.valueMissing
                      : plainPoints(points, l10n.localeName),
                  style: theme.textTheme.titleSmall,
                ),
              ),
          ],
        ),
      ),
    );
  }
}
