import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/player_avatar.dart';
import 'package:qfl/features/fantasy/data/pick_refusal_label.dart';
import 'package:qfl/features/fantasy/data/player_calendar.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/widgets/player_facts.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Строка прайс-листа: кого можно взять, за сколько, в какой он форме и
/// почему нельзя.
///
/// Публичный, а не приватный класс листа выбора: та же строка рисует лист
/// выбора игрока (`showPlayerPicker`, амплуа задано местом на поле, тап
/// берёт игрока) и полноэкранный прайс-лист-справочник (неделя 12b, тап по
/// строке не выбирает никого — экран открывается вне сборки состава). Второй
/// разбор строки прайс-листа расходился бы с первым на первом же новом
/// показателе (та же причина, по которой в `PlayerFacts` вынесены факты
/// игрока).
///
/// Тап по строке берёт игрока, разворот — по отдельной кнопке (решение kickoff
/// этапа 6 недели 8). Наоборот было бы дороже там, где дороже всего: состав
/// собирается пятнадцатью выборами подряд, и лишний жест на каждом стоит
/// больше, чем экономит на редком заглядывании в статистику.
class PriceListRow extends StatefulWidget {
  /// Создаёт строку прайс-листа.
  ///
  /// [refusal] и [onPick] вместе описывают лист выбора: `null` у обоих —
  /// строка справочная, тап по ней ничего не берёт. [upcoming] — ближайшие
  /// туры клуба для колонки FDR полноэкранного прайс-листа; пустой список —
  /// колонки нет (лист выбора игрока её не показывает: место на поле важнее
  /// туров вперёд, чем и так занята подпись линии).
  const PriceListRow({
    required this.price,
    this.refusal,
    this.onPick,
    this.upcoming = const [],
    super.key,
  });

  /// Строка прайс-листа игрока.
  final PlayerPrice price;

  /// Причина отказа при выборе состава; `null` — можно выбрать, или строка
  /// справочная и выбора нет вовсе.
  final PickRefusal? refusal;

  /// Действие тапа по строке; `null` — строка справочная, тап не берёт игрока.
  final VoidCallback? onPick;

  /// Ближайшие туры клуба для колонки FDR; пустой список — колонки нет.
  final List<CalendarRound> upcoming;

  @override
  State<PriceListRow> createState() => _PriceListRowState();
}

class _PriceListRowState extends State<PriceListRow> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final price = widget.price;
    final club = price.club;
    final refusal = widget.refusal;
    final onPick = widget.onPick;
    final missesRound = price.availability?.status.missesRound ?? false;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Нажатие висит на `InkWell` вокруг строки, а не на `ListTile.onTap`:
        // показателей в строке стало больше, чем помещается в подзаголовок
        // плитки (она считает высоту по трём строкам текста и обрезает
        // остальное), и они вынесены под неё. Разворот в область нажатия не
        // входит — иначе чтение статистики заканчивалось бы покупкой.
        InkWell(
          onTap: refusal == null ? onPick : null,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              ListTile(
                // Недоступный игрок остаётся в списке недоступным, а не
                // исчезает из него: по цене того, кого не потянуть, человек
                // понимает, кого надо продать. `enabled` здесь только про вид
                // и про скринридер — нажатие уже снято выше.
                enabled: refusal == null,
                isThreeLine: missesRound,
                // Лицо, а не логотип клуба (решение 1 kickoff этапа 3):
                // строка про игрока, и в её знаке стоит он сам. Клуб из
                // строки не пропал — он подписан названием ниже, и лимит
                // «три из одного клуба» читается оттуда.
                leading: PlayerAvatar(photoUrl: price.player.photoUrlAvatar),
                title: Text(price.player.name),
                subtitle: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      refusal == null ? club?.name ?? '' : refusal.label(l10n),
                      style: refusal == null
                          ? null
                          : theme.textTheme.bodySmall?.copyWith(
                              color: theme.colorScheme.error,
                            ),
                    ),
                    if (missesRound) const _MissesRound(),
                  ],
                ),
                // Цена и шеврон стоят рядом, а не друг под другом: плитка
                // отводит хвосту высоту своих строк, и кнопка под ценой в неё
                // не помещается (переполнение на 12 пикселей).
                trailing: Row(
                  mainAxisSize: MainAxisSize.min,
                  spacing: AppSpacing.xs,
                  children: [
                    Text(
                      Money.parse(price.price).format(l10n.localeName),
                      style: theme.textTheme.titleSmall,
                    ),
                    IconButton(
                      // Разворот остаётся живым и у недоступного игрока:
                      // «почему нельзя» и «стоит ли продавать своего ради
                      // него» — вопросы, на которые отвечает как раз карточка.
                      onPressed: () => setState(() => _expanded = !_expanded),
                      tooltip: _expanded
                          ? l10n.fantasyPickCollapse
                          : l10n.fantasyPickExpand,
                      icon: Icon(
                        _expanded ? Icons.expand_less : Icons.expand_more,
                      ),
                    ),
                  ],
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(
                  AppSpacing.lg,
                  0,
                  AppSpacing.lg,
                  AppSpacing.xs,
                ),
                child: PlayerMetrics(price: price),
              ),
              // Ближайшие туры — только там, где их спрашивали (полноэкранный
              // прайс-лист): лист выбора уже называет соперника открытого тура
              // подписью линии, и три тура вперёд под каждой из пятнадцати
              // строк выбора занимали бы место без вопроса, который решают.
              for (final round in widget.upcoming)
                CalendarRow(round: round, showPoints: false),
            ],
          ),
        ),
        if (_expanded) PlayerFacts(price: price),
      ],
    );
  }
}

/// Пометка «пропускает тур» — до выбора, а не после сохранения состава.
///
/// Только дисквалификация (`missesRound`): она означает пропуск наверняка.
/// Травма и «под вопросом» — сведения о риске, и показывать их тем же знаком
/// значило бы отговаривать от игрока, который выйдет в основе; их человек
/// читает в развороте вместе с источником сведений.
class _MissesRound extends StatelessWidget {
  const _MissesRound();

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Row(
      spacing: AppSpacing.xs,
      children: [
        Icon(
          Icons.block,
          size: AppSizes.rowMarkIcon,
          color: theme.colorScheme.error,
        ),
        // Подпись переносится, а не обрезается: на ширине телефона строка
        // «Турды өткізеді» вместе со знаком не влезает в подзаголовок рядом с
        // ценой и шевроном (переполнение на 41 пиксель), а пометка про
        // пропущенный тур — последнее, что стоит прятать за многоточием.
        Expanded(
          child: Text(
            l10n.fantasyPickMissesRound,
            style: theme.textTheme.bodySmall?.copyWith(
              color: theme.colorScheme.error,
            ),
          ),
        ),
      ],
    );
  }
}
