import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/core/widgets/armband.dart';
import 'package:qfl/core/widgets/bench_order_mark.dart';
import 'package:qfl/core/widgets/club_kit.dart';
import 'package:qfl/core/widgets/position_label.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Состав списком: те же пятнадцать, сгруппированные по линиям (§4.1).
///
/// Второе представление состава, а не второй экран: раскладку оно берёт у той
/// же `SquadLayout`, а правит тот же черновик — тап по строке открывает панель
/// игрока, ту же самую, что тап по карточке на поле. Своих действий у списка
/// нет вовсе, и это главное: два набора действий над одним составом означали
/// бы два источника правды о нём.
///
/// Показывает список то же, что карточка на поле, — форму, фамилию и
/// соперника: отличается он плотностью, а не набором фактов (решение kickoff
/// этапа 5 недели 10). Цифры игрока лежат уровнем глубже, в панели, и
/// повторять их в строке значило бы платить высотой строки за то, ради чего
/// список и заведён, — за состав, помещающийся в экран целиком. Исключение
/// одно и оно приходит снаружи: цена, когда список показывают трансферы. Там
/// она не «ещё одна цифра игрока», а предмет выбора, и стоит в строке ровно
/// потому же, почему стоит на карточке поля.
///
/// Своего клуба строка НЕ называет, как не называет его и карточка поля: имя
/// клуба рядом с именем соперника, в одном стиле и в одной строке, читалось
/// как перечисление двух клубов — «Астана  Атырау (Қ)», и понять, кто из них
/// чей, можно было только по букве в скобке (найдено прогоном на эмуляторе).
/// Клуб при этом не потерян: его несёт форма слева, и лимит §4.1 «не больше
/// троих из клуба» читается по ней так же, как на газоне.
class SquadRows extends StatelessWidget {
  /// Создаёт список по раскладке [layout].
  const SquadRows({
    required this.layout,
    required this.opponents,
    required this.onPlayer,
    this.prices = PriceCatalog.empty,
    this.selectedId,
    super.key,
  });

  /// Раскладка состава — та же, что рисует поле.
  final SquadLayout layout;

  /// Соперники клубов в этом туре.
  final RoundOpponents opponents;

  /// Цены игроков серии; пустой каталог — цен в строках нет.
  ///
  /// Те же цены, что на карточках поля, и по той же причине: список — второе
  /// представление одного состава, и набор фактов у них общий.
  final PriceCatalog prices;

  /// Тап по строке; `null` — строки не нажимаются.
  final void Function(SquadPlayer player)? onPlayer;

  /// Игрок, которому ищут пару для обмена; `null` — обмен не начат.
  ///
  /// Выделением, а не отдельным режимом списка: обмен начинается в панели и
  /// заканчивается тапом по второму игроку — в списке тем же, что на поле.
  final int? selectedId;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final (position, players) in layout.starters) ...[
          // Подпись линии, а не заголовок секции: секция здесь одна — старт, —
          // и её заголовок уже стоит выше, над обоими представлениями.
          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg,
              AppSpacing.sm,
              AppSpacing.lg,
              AppSpacing.xs,
            ),
            child: Align(
              alignment: AlignmentDirectional.centerStart,
              child: PositionLabel(position: position),
            ),
          ),
          for (final player in players) _row(player),
        ],
        const SizedBox(height: AppSpacing.lg),
        SectionTitle(title: l10n.fantasyBenchTitle),
        // Скамейка идёт в порядке автозамен и по линиям НЕ группируется:
        // порядок решает, кто выйдет вместо не сыгравшего (§4.1), и группы
        // амплуа его бы перемешали. Амплуа запасного поэтому стоит в самой
        // строке, рядом с фамилией.
        for (final (index, player) in layout.bench.indexed)
          _row(player, benchOrder: index + 1),
      ],
    );
  }

  /// Строка игрока; [benchOrder] — каким по счёту он выйдет на замену.
  Widget _row(SquadPlayer player, {int? benchOrder}) {
    final onPlayer = this.onPlayer;
    final id = player.player.id;

    return _SquadRow(
      player: player,
      opponents: opponents.of(player.club?.id),
      price: prices[id],
      isCaptain: layout.captainId == id,
      isViceCaptain: layout.viceCaptainId == id,
      benchOrder: benchOrder,
      isSelected: selectedId == id,
      onTap: onPlayer == null ? null : () => onPlayer(player),
    );
  }
}

/// Строка состава: форма знаком, фамилия, соперник и повязка.
///
/// Форма стоит там же, где в других списках приложения стоят логотип клуба и
/// лицо игрока, — знаком слева: строки всех списков держат один ритм. Картинки
/// у клуба может не быть вовсе (рубильник §5.2, неразложенный стенд), и тогда
/// на её месте остаётся цвет формы — тот же запасной путь, что на карточке
/// поля, и по той же причине: цвета бэкенд обещает непустыми всегда. Клуб
/// игрока строка называет только этим знаком (см. [SquadRows]).
class _SquadRow extends StatelessWidget {
  const _SquadRow({
    required this.player,
    required this.opponents,
    required this.price,
    required this.isCaptain,
    required this.isViceCaptain,
    required this.benchOrder,
    required this.isSelected,
    required this.onTap,
  });

  final SquadPlayer player;
  final List<Opponent> opponents;
  final PlayerPrice? price;
  final bool isCaptain;
  final bool isViceCaptain;
  final int? benchOrder;
  final bool isSelected;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final club = player.club;
    final benchOrder = this.benchOrder;
    final kit = clubColor(context, club?.kitPrimaryColor);

    // Одним узлом для скринридера, как карточка на поле: фамилия, амплуа,
    // соперник и повязка читаются вместе, а не четырьмя касаниями.
    return MergeSemantics(
      child: ListTile(
        selected: isSelected,
        onTap: onTap,
        leading: SizedBox(
          width: AppSizes.squadRowKit,
          child: ClubKit(
            // Клуб замороженный, серии: строка красится формой того клуба, за
            // который игрок заявлен в составе, а не текущего из справочника.
            imageUrl: club?.kitImageUrl ?? '',
            color: kit,
            height: AppSizes.squadRowKit,
          ),
        ),
        title: Semantics(
          label: l10n.fantasySlotSemantics(
            player.player.lastName,
            player.player.position.label(l10n),
          ),
          child: ExcludeSemantics(
            child: Text(
              // Фамилия, а не полное имя, — как на карточке поля: различает
              // игроков именно она, и список рядом с полем обязан называть их
              // одинаково.
              player.player.lastName,
              maxLines: 1,
              overflow: TextOverflow.ellipsis,
            ),
          ),
        ),
        // `Wrap`, а не `Row`: в сдвоенном туре соперников двое, и вместе с
        // подписью амплуа запасного они не встают в строку телефона — тест
        // поймал переполнение на 42 точки при ширине 360. Ужимать их до
        // многоточия было бы хуже, чем перенести: подпись соперника и так
        // короткая, и ужатой она перестаёт называть клуб.
        subtitle: Wrap(
          spacing: AppSpacing.sm,
          runSpacing: AppSpacing.xs,
          crossAxisAlignment: WrapCrossAlignment.center,
          children: [
            // Амплуа — только у запасных: у игроков старта его уже сказала
            // подпись линии, под которой они стоят.
            if (benchOrder != null)
              PositionLabel(position: player.player.position),
            // Соперники — оба: в сдвоенном туре клуб играет дважды, и показать
            // один матч из двух значило бы соврать о туре. Пустой список —
            // законное состояние (матча в туре нет, справочник не доехал), и
            // тогда подписи просто нет.
            for (final opponent in opponents)
              OpponentLabel(opponent: opponent),
          ],
        ),
        trailing: Row(
          mainAxisSize: MainAxisSize.min,
          spacing: AppSpacing.sm,
          children: [
            // Цена — перед знаками, у самого края: в списке по ней читают тех
            // же игроков, что на поле (снимок `17.17.50.jpg`), и ставить её в
            // подзаголовок к сопернику значило бы смешать факт серии с фактом
            // тура.
            if (price case final price?)
              Semantics(
                label: l10n.fantasySlotPriceSemantics(
                  Money.parse(price.price).format(l10n.localeName),
                ),
                child: ExcludeSemantics(
                  child: Text(
                    Money.parse(price.price).format(l10n.localeName),
                    style: Theme.of(context).textTheme.labelLarge,
                  ),
                ),
              ),
            _Marks(
              isCaptain: isCaptain,
              isViceCaptain: isViceCaptain,
              benchOrder: benchOrder,
            ),
          ],
        ),
      ),
    );
  }
}

/// Знаки строки: повязка и очередь автозамены.
///
/// Показываются оба, а не один вместо другого, — как в углах карточки на поле:
/// в несохранённом составе повязка может оказаться на запасном (правка идёт до
/// проверки схемы), и спрятать очередь значило бы скрыть, каким по счёту он
/// выйдет.
class _Marks extends StatelessWidget {
  const _Marks({
    required this.isCaptain,
    required this.isViceCaptain,
    required this.benchOrder,
  });

  final bool isCaptain;
  final bool isViceCaptain;
  final int? benchOrder;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final benchOrder = this.benchOrder;

    return Row(
      mainAxisSize: MainAxisSize.min,
      spacing: AppSpacing.sm,
      children: [
        // Контура нет, в отличие от карточки поля: повязка стоит на цвете
        // темы, а не поверх формы клуба, и фон здесь известен.
        if (isCaptain)
          Armband(short: l10n.fantasyCaptainShort, full: l10n.fantasyCaptain)
        else if (isViceCaptain)
          Armband(
            short: l10n.fantasyViceCaptainShort,
            full: l10n.fantasyViceCaptain,
          ),
        if (benchOrder != null)
          // Цифра глазам, слово — скринридеру: «2» вслух не говорит ничего, а
          // очередь автозамен — правило, а не украшение. Знак тот же, что на
          // газоне, без заливки: под ним обычный фон экрана, а не футболка.
          Semantics(
            label: l10n.fantasyBenchOrderSemantics(benchOrder),
            child: ExcludeSemantics(child: BenchOrderMark(order: benchOrder)),
          ),
      ],
    );
  }
}
