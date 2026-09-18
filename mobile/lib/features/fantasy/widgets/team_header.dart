import 'package:flutter/material.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/busy_filled_button.dart';
import 'package:qfl/core/widgets/team_emblem.dart';
import 'package:qfl/features/fantasy/data/transfer_preview.dart';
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
    this.isDirty = false,
    this.isSaving = false,
    this.onSave,
    this.onChips,
    this.onEmblem,
    this.budgetLeft,
    this.preview,
    super.key,
  });

  /// Команда пользователя.
  final MyTeam team;

  /// Дедлайн прошёл, пока экран открыт.
  final VoidCallback onDeadlinePassed;

  /// В составе есть несохранённые правки: кнопка сохранения показывается.
  ///
  /// Кнопка живёт в шапке, а не полосой над навигацией (решение kickoff 4b):
  /// §8 держит здесь бюджет, трансферы и отсчёт — всё, на что человек смотрит,
  /// решая, менять ли состав, — и результат решения жмётся там же.
  final bool isDirty;

  /// Запрос сохранения в полёте: кнопка ждёт ответа и второго `PUT` не шлёт.
  final bool isSaving;

  /// Сохранить состав; `null` — сохранить его пока нельзя, и почему именно,
  /// объясняет плашка над полем.
  final VoidCallback? onSave;

  /// Открыть фишки тура; `null` — открытого тура нет, играть их некуда.
  final VoidCallback? onChips;

  /// Открыть выбор эмблемы; `null` — эмблема показывается, но не нажимается.
  ///
  /// Нажатием, а не отдельной строкой настроек: эмблема — единственное, что
  /// про неё можно сделать, и меню из одного пункта было бы лишним шагом.
  final VoidCallback? onEmblem;

  /// Остаток бюджета с учётом несохранённого; `null` — считать не по чему, и
  /// показывается остаток, посчитанный сервером.
  ///
  /// §8 требует держать бюджет на виду всегда, и «всегда» включает момент
  /// выбора игрока: остаток обязан меняться в тот же кадр, что и состав, —
  /// иначе человек выбирает, глядя на деньги, которых у него уже нет.
  final Money? budgetLeft;

  /// Во что обойдётся правка, если сохранить её сейчас; `null` — считать
  /// нечего.
  final TransferPreview? preview;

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
    final preview = this.preview;
    // Остаток бесплатных — из предпросмотра, а не из ответа сервера: сервер
    // называет их числом НА ВХОДЕ в тур (`free_transfers_for`), то есть без
    // учёта правки, которую человек делает прямо сейчас.
    final transfers = preview?.freeLeft ?? team.freeTransfers;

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
            Row(
              children: [
                _Emblem(
                  symbol: team.emblemSymbol,
                  color: team.emblemColor,
                  onTap: onEmblem,
                ),
                const SizedBox(width: AppSpacing.md),
                Expanded(
                  child: Text(team.name, style: theme.textTheme.titleMedium),
                ),
                if (onChips case final onChips?)
                  IconButton(
                    onPressed: onChips,
                    tooltip: l10n.fantasyChipsTitle,
                    icon: const Icon(Icons.auto_awesome_outlined),
                  ),
                if (isDirty)
                  BusyFilledButton(
                    label: l10n.fantasySave,
                    onPressed: onSave,
                    isBusy: isSaving,
                  ),
              ],
            ),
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
                    value: (budgetLeft ?? Money.parse(team.budgetLeft)).format(
                      locale,
                    ),
                  ),
                ),
                // Трансферов нет, пока нет открытого тура: показывать вместо
                // числа ноль значило бы соврать — их не «израсходовали».
                if (transfers != null)
                  Expanded(
                    child: _Fact(
                      label: l10n.fantasyTransfersLabel,
                      value: '$transfers',
                      hint: _priceOf(preview, l10n),
                      isAlert: !(preview?.isFree ?? true),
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

/// Эмблема команды в шапке: знак, который открывает свой выбор.
///
/// Эмблема молчит для скринридера сама (`TeamEmblem`), а говорит область
/// нажатия: произносить надо не «щит на золотом», а то, что случится по
/// нажатию, — символ и цвет человек увидит в самом листе.
class _Emblem extends StatelessWidget {
  const _Emblem({required this.symbol, required this.color, this.onTap});

  final EmblemSymbolEnum symbol;
  final EmblemColorEnum color;

  /// Открыть выбор; `null` — эмблема остаётся картинкой.
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final emblem = TeamEmblem(symbol: symbol, color: color);
    final onTap = this.onTap;
    if (onTap == null) return emblem;

    final l10n = AppL10n.of(context);

    return Tooltip(
      message: l10n.fantasyEmblemChange,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppRadius.sm),
        // Знак 40 точек, область нажатия — 48: меньше по Material нельзя, а
        // увеличивать сам знак значило бы перетянуть им название команды.
        child: Semantics(
          label: l10n.fantasyEmblemChange,
          button: true,
          child: SizedBox(
            width: AppSizes.buttonHeight,
            height: AppSizes.buttonHeight,
            child: Center(child: emblem),
          ),
        ),
      ),
    );
  }
}

/// Цена правки словами; `null` — правка ничего не меняет.
///
/// Показывается всегда, когда трансферы есть, а не только когда они платные:
/// «1 трансфер» без цены — это подтверждение, что бесплатный ещё не потрачен.
String? _priceOf(TransferPreview? preview, AppL10n l10n) {
  if (preview == null || preview.transfers == 0) return null;

  final made = l10n.fantasyTransfersMade(preview.transfers);
  return preview.isFree
      ? made
      : l10n.fantasyTransferSummary(
          made,
          l10n.fantasyTransferCost(preview.cost),
        );
}

/// Подпись и значение одного факта шапки.
///
/// Не `FactRow` из `core/widgets`: та строит строку «подпись слева, значение
/// справа» на всю ширину, а здесь три факта стоят колонками рядом, и один из
/// них — тикающий виджет, а не текст.
class _Fact extends StatelessWidget {
  const _Fact({
    required this.label,
    this.value,
    this.child,
    this.hint,
    this.isAlert = false,
  });

  final String label;
  final String? value;
  final Widget? child;

  /// Строка под значением: чем правка обернётся; `null` — нечем.
  final String? hint;

  /// Подсказка про потерю очков, а не про состояние: другой цвет.
  final bool isAlert;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final value = this.value;
    final hint = this.hint;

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
        if (hint != null)
          Text(
            hint,
            style: theme.textTheme.labelSmall?.copyWith(
              color: isAlert
                  ? theme.colorScheme.error
                  : theme.colorScheme.onSurfaceVariant,
            ),
          ),
      ],
    );
  }
}
