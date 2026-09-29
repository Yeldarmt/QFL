import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/fact_row.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/catalog/widgets/season_stats_table.dart';
import 'package:qfl/features/fantasy/data/player_calendar.dart';
import 'package:qfl/features/fantasy/widgets/form_sparkline.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Что известно об игроке из строки прайс-листа: статус, форма и статистика.
///
/// Родилось разворотом строки выбора, а с этапа 4 недели 10 показывается ещё
/// и панелью игрока на поле. Вынесено сюда, а не скопировано: набор фактов об
/// игроке — один и тот же в обоих местах, и вторая копия разошлась бы с первой
/// на первом же новом показателе (та же причина, по которой `Armband` живёт в
/// ядре).
class PlayerFacts extends StatelessWidget {
  /// Создаёт карточку фактов по строке прайс-листа [price].
  const PlayerFacts({required this.price, super.key});

  /// Строка прайс-листа игрока.
  final PlayerPrice price;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final availability = price.availability;
    final stats = price.seasonStats;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Источник статуса едет пометкой рядом со значением: «отметил
        // администратор» и «сообщил источник» — утверждения разной надёжности,
        // и §4.3 требует показывать, на чём стоит то, что система говорит об
        // игроке. Заметки администратора здесь нет намеренно: она одноязычна и
        // в казахском интерфейсе приехала бы на языке ввода.
        if (availability != null)
          FactRow(
            label: l10n.fantasyPickAvailabilityLabel,
            value: availability.status.label(l10n),
            badge: availability.origin.label(l10n),
          ),
        SectionTitle(title: l10n.fantasyPickFormChart),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
          // Рисунок озвучить нечем, поэтому у него подпись заголовка секции:
          // без неё скринридер доходит до пустого места посреди карточки.
          child: Semantics(
            label: l10n.fantasyPickFormChart,
            child: FormSparkline(points: price.form),
          ),
        ),
        if (stats == null)
          Padding(
            padding: const EdgeInsets.all(AppSpacing.lg),
            child: Text(l10n.fantasyPickNoStats),
          )
        else
          // Амплуа берётся из строки прайс-листа, а не из справочника игрока:
          // серия его замораживает, и набор показателей обязан совпасть с тем,
          // по которому считается состав.
          SeasonStatsTable(stats: stats, position: price.position),
        const SizedBox(height: AppSpacing.sm),
      ],
    );
  }
}

/// Показатели игрока: очки за серию, форма и доля владения.
///
/// Иконка со значением, без словесной подписи — решение заказчика от
/// 2026-09-17, принятое просмотром обоих видов на телефоне. Со подписями
/// строка выходила вдвое выше, и на экран помещалось 4,5 игрока вместо 5,5:
/// три казахские подписи в строку телефона не встают («Таңдау үлесі» вдвое
/// длиннее «Ұпай»), и значения уезжали на вторую строку под каждым числом.
/// Подпись при этом не потеряна — её несёт `Semantics` (см. `_Metric`).
///
/// В строке прайс-листа стоит под плиткой, а не в её подзаголовке: там на
/// показатели остаётся 159 пикселей из 411 (логотип слева, цена с шевроном
/// справа), и три значения в них не помещаются — тест ширины телефона поймал
/// переполнение на 42 пикселя.
class PlayerMetrics extends StatelessWidget {
  /// Создаёт строку показателей по строке прайс-листа [price].
  const PlayerMetrics({required this.price, super.key});

  /// Строка прайс-листа игрока.
  final PlayerPrice price;

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final locale = l10n.localeName;
    final points = price.points;
    final form = price.formAverage;
    final ownership = price.ownership;

    return Row(
      spacing: AppSpacing.lg,
      children: [
        // Прочерк, а не ноль: «не выходил на поле» и «сыграл и не заработал» —
        // разные утверждения, и контракт различает их намеренно.
        _Metric(
          icon: Icons.sports_score,
          label: l10n.fantasyPickPointsLabel,
          value: points == null
              ? l10n.valueMissing
              : plainPoints(points, locale),
        ),
        _Metric(
          icon: Icons.show_chart,
          label: l10n.fantasyPickFormLabel,
          value: form == null ? l10n.valueMissing : averagePoints(form, locale),
        ),
        _Metric(
          icon: Icons.groups_outlined,
          label: l10n.fantasyPickOwnershipLabel,
          value: ownership == null
              ? l10n.valueMissing
              : _ownershipShare(ownership, locale),
        ),
      ],
    );
  }
}

/// Показатель: иконка со значением.
///
/// Подпись уходит в `Semantics`, а не исчезает: без неё скринридер прочитал бы
/// «12,3 %», не сказав, чья это доля, — иконку он озвучить не может. Текстом на
/// экране подписи не стоят по решению заказчика о высоте строки (см.
/// [PlayerMetrics]), и берутся они по-прежнему из ARB, а не склеиваются здесь.
class _Metric extends StatelessWidget {
  const _Metric({
    required this.icon,
    required this.label,
    required this.value,
  });

  final IconData icon;
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Semantics(
      label: label,
      value: value,
      excludeSemantics: true,
      child: Row(
        spacing: AppSpacing.xs,
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(
            icon,
            size: AppSizes.rowMarkIcon,
            color: theme.colorScheme.onSurfaceVariant,
          ),
          Text(value, style: theme.textTheme.labelMedium),
        ],
      ),
    );
  }
}

/// Доля владения: «12,3 %».
///
/// Через `decimalPercentPattern`, а не склейкой числа со знаком процента:
/// и сам знак, и пробел перед ним, и разделитель дробной части зависят от
/// языка, а склейка зашила бы русский вид во все три локали.
String _ownershipShare(double share, String locale) =>
    NumberFormat.decimalPercentPattern(
      locale: locale,
      decimalDigits: 1,
    ).format(share / 100);

/// Раздел календаря: прошедшие туры с очками или ближайшие матчи.
///
/// Публичный, а не только панели игрока: прайс-лист своим экраном (неделя
/// 12b) рисует ближайшие туры той же строкой (`CalendarRow`) без этого
/// заголовка секции — второй разбор `CalendarRound` расходился бы с этим на
/// первом же новом поле контракта.
class PlayerCalendarSection extends StatelessWidget {
  /// Создаёт раздел календаря.
  const PlayerCalendarSection({
    required this.title,
    required this.rounds,
    required this.empty,
    required this.showPoints,
    super.key,
  });

  /// Заголовок раздела.
  final String title;

  /// Туры раздела, от раннего к позднему.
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
          CalendarRow(round: round, showPoints: showPoints),
    ],
  );
}

/// Строка календаря: тур, соперник и очки за него.
class CalendarRow extends StatelessWidget {
  /// Создаёт строку календаря по туру [round].
  const CalendarRow({
    required this.round,
    required this.showPoints,
    super.key,
  });

  /// Тур календаря: соперники клуба и очки игрока за него.
  final CalendarRound round;

  /// Показывать ли очки за тур: у будущих матчей их нет и быть не может.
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
