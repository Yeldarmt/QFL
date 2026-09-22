import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/points_format.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/fact_row.dart';
import 'package:qfl/core/widgets/section_title.dart';
import 'package:qfl/features/catalog/widgets/season_stats_table.dart';
import 'package:qfl/features/fantasy/widgets/form_sparkline.dart';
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
