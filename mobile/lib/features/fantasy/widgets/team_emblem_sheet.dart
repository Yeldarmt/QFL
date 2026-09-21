import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/emblem_palette.dart';
import 'package:qfl/core/theme/hex_color.dart';
import 'package:qfl/core/widgets/busy_filled_button.dart';
import 'package:qfl/core/widgets/team_emblem.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Открывает лист выбора эмблемы команды.
Future<void> showTeamEmblemSheet(BuildContext context) =>
    showModalBottomSheet<void>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (context) => const _TeamEmblemSheet(),
    );

/// Выбор символа и цвета эмблемы.
///
/// Набор берётся из перечислений контракта (`$valuesDefined`), а не из списка
/// в приложении: перечисление приезжает из схемы вместе с клиентом, и добавь
/// сервер символ — витрина покажет его после `make gen-api`, а не после правки
/// двух списков в разных репозиториях (§11).
///
/// Выбор накапливается в листе и уходит на сервер одной записью по кнопке:
/// символ и цвет — одно решение, и запись по каждому тапу давала бы и лишние
/// запросы, и промежуточную эмблему «новый символ на старом цвете», которую
/// человек не выбирал.
class _TeamEmblemSheet extends ConsumerStatefulWidget {
  const _TeamEmblemSheet();

  @override
  ConsumerState<_TeamEmblemSheet> createState() => _TeamEmblemSheetState();
}

class _TeamEmblemSheetState extends ConsumerState<_TeamEmblemSheet> {
  EmblemSymbolEnum? _symbol;
  EmblemColorEnum? _color;

  /// Запрос в полёте: второй записи не будет, пока не ответила первая.
  bool _isBusy = false;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final team = ref.watch(myTeamProvider).value;
    if (team == null) return const SizedBox.shrink();

    // Выбранное, а пока не выбрано — то, что у команды уже стоит: лист
    // открывается с её эмблемой, а не с пустым местом.
    final symbol = _symbol ?? team.emblemSymbol;
    final color = _color ?? team.emblemColor;
    final isChanged = symbol != team.emblemSymbol || color != team.emblemColor;

    return SafeArea(
      child: SingleChildScrollView(
        padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg,
          vertical: AppSpacing.md,
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Row(
              children: [
                // Заголовок листа — заголовок и для скринридера, как в листе
                // фишек и в выборе языка.
                Expanded(
                  child: Semantics(
                    header: true,
                    child: Text(
                      l10n.fantasyEmblemTitle,
                      style: theme.textTheme.titleMedium,
                    ),
                  ),
                ),
                // Выбранное целиком, рядом с заголовком: символ и цвет
                // выбираются порознь, и увидеть их вместе больше негде.
                TeamEmblem(symbol: symbol, color: color),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            _GroupLabel(text: l10n.fantasyEmblemSymbolLabel),
            Wrap(
              spacing: AppSpacing.sm,
              runSpacing: AppSpacing.sm,
              children: [
                for (final option in EmblemSymbolEnum.$valuesDefined)
                  _Option(
                    label: option.label(l10n),
                    isSelected: option == symbol,
                    onTap: () => setState(() => _symbol = option),
                    child: Icon(
                      iconOfEmblemSymbol(option),
                      color: theme.colorScheme.onSurface,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            _GroupLabel(text: l10n.fantasyEmblemColorLabel),
            Wrap(
              spacing: AppSpacing.sm,
              runSpacing: AppSpacing.sm,
              children: [
                for (final option in EmblemColorEnum.$valuesDefined)
                  _Option(
                    label: option.label(l10n),
                    isSelected: option == color,
                    onTap: () => setState(() => _color = option),
                    // Цвет показывается собой, но не одной заливкой: символ
                    // поверх — то же, что человек увидит в шапке, и заодно
                    // проверка, что знак на этом цвете читается.
                    child: Container(
                      decoration: BoxDecoration(
                        color: emblemColorOf(option),
                        shape: BoxShape.circle,
                      ),
                      child: Icon(
                        iconOfEmblemSymbol(symbol),
                        size: AppSizes.noticeIcon,
                        color: readableOn(emblemColorOf(option)),
                      ),
                    ),
                  ),
              ],
            ),
            const SizedBox(height: AppSpacing.lg),
            BusyFilledButton(
              label: l10n.fantasySave,
              isBusy: _isBusy,
              // Ничего не выбрано заново — сохранять нечего: кнопка, пишущая
              // ту же эмблему, обещала бы изменение, которого не произошло.
              onPressed: isChanged ? () => _save(symbol, color) : null,
            ),
          ],
        ),
      ),
    );
  }

  /// Пишет выбранную эмблему и закрывает лист.
  ///
  /// Отказ лист не закрывает и показывает подписью кода: причина относится к
  /// тому, на что человек только что смотрел, — как в листе фишек.
  Future<void> _save(EmblemSymbolEnum symbol, EmblemColorEnum color) async {
    if (_isBusy) return;
    final l10n = AppL10n.of(context);
    final messenger = ScaffoldMessenger.of(context);
    final navigator = Navigator.of(context);

    setState(() => _isBusy = true);
    try {
      await ref.read(myTeamProvider.notifier).setEmblem(symbol, color);
      messenger.showSnackBar(
        SnackBar(content: Text(l10n.fantasyEmblemSaved)),
      );
      navigator.pop();
    } on ApiException catch (error) {
      messenger.showSnackBar(
        SnackBar(content: Text(apiErrorLabel(error, l10n))),
      );
    } finally {
      if (mounted) setState(() => _isBusy = false);
    }
  }
}

/// Подпись группы вариантов.
class _GroupLabel extends StatelessWidget {
  const _GroupLabel({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.only(bottom: AppSpacing.sm),
    child: Text(text, style: Theme.of(context).textTheme.labelLarge),
  );
}

/// Один вариант набора: знак в области нажатия с подписью для скринридера.
class _Option extends StatelessWidget {
  const _Option({
    required this.label,
    required this.isSelected,
    required this.onTap,
    required this.child,
  });

  /// Название варианта словами — то, что произносит скринридер.
  final String label;

  /// Вариант стоит у команды сейчас.
  final bool isSelected;

  final VoidCallback onTap;

  /// Знак варианта: символ или цвет.
  final Widget child;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Semantics(
      label: label,
      // Выбранный вариант объявлен выбранным, а не только обведён рамкой:
      // рамку скринридер не произносит.
      selected: isSelected,
      button: true,
      child: InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(AppRadius.sm),
        child: Container(
          width: AppSizes.buttonHeight,
          height: AppSizes.buttonHeight,
          alignment: Alignment.center,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(AppRadius.sm),
            border: Border.all(
              color: isSelected
                  ? theme.colorScheme.primary
                  : theme.colorScheme.outline,
              width: isSelected ? 2 : 1,
            ),
          ),
          child: ExcludeSemantics(child: child),
        ),
      ),
    );
  }
}
