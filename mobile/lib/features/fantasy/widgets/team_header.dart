import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/features/fantasy/widgets/deadline_countdown.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Шапка «Моей команды»: бюджет, трансферы и обратный отсчёт.
///
/// Три факта в одной строке, а не в трёх местах экрана: §8 требует держать их
/// на виду **всегда**, то есть они не должны уезжать за границу прокрутки
/// вместе с полем. Поэтому шапка стоит над прокручиваемой частью.
class TeamHeader extends StatelessWidget {
  /// Создаёт шапку команды.
  const TeamHeader({
    required this.team,
    required this.onDeadlinePassed,
    super.key,
  });

  /// Команда пользователя.
  final MyTeam team;

  /// Дедлайн прошёл, пока экран открыт.
  final VoidCallback onDeadlinePassed;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    // `l10n.localeName`, а не `Localizations.localeOf(...).toString()`: он
    // прогнан через `Intl.canonicalizedLocale`, то есть это ровно та форма,
    // которую ждёт `intl`. Так же берут локаль все четыре соседних места
    // форматирования в репозитории.
    final locale = l10n.localeName;
    final round = team.round;
    final transfers = team.freeTransfers;

    return Material(
      color: theme.colorScheme.surfaceContainerHighest,
      child: Padding(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.md,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(team.name, style: theme.textTheme.titleMedium),
            const SizedBox(height: AppSpacing.sm),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: _Fact(
                    label: l10n.fantasyBudgetLabel,
                    // Бюджет приходит строкой и разбирается `Money`: копить
                    // его в double значило бы показать 99,99999 там, где
                    // сервер прислал ровно 100,0.
                    value: Money.parse(team.budgetLeft).format(locale),
                  ),
                ),
                // Трансферов нет, пока нет открытого тура: показывать вместо
                // числа ноль значило бы соврать — их не «израсходовали».
                if (transfers != null)
                  Expanded(
                    child: _Fact(
                      label: l10n.fantasyTransfersLabel,
                      value: '$transfers',
                    ),
                  ),
                if (round != null)
                  Expanded(
                    child: _Fact(
                      label: l10n.fantasyDeadlineLabel,
                      child: DeadlineCountdown(
                        deadline: round.deadlineAt,
                        onExpired: onDeadlinePassed,
                      ),
                    ),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// Подпись и значение одного факта шапки.
///
/// Не `FactRow` из `core/widgets`: та строит строку «подпись слева, значение
/// справа» на всю ширину, а здесь три факта стоят колонками рядом, и один из
/// них — тикающий виджет, а не текст.
class _Fact extends StatelessWidget {
  const _Fact({required this.label, this.value, this.child});

  final String label;
  final String? value;
  final Widget? child;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final value = this.value;

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          label,
          style: theme.textTheme.labelSmall?.copyWith(
            color: theme.colorScheme.onSurfaceVariant,
          ),
        ),
        const SizedBox(height: AppSpacing.xs),
        if (value != null)
          Text(value, style: theme.textTheme.titleMedium)
        else
          ?child,
      ],
    );
  }
}
