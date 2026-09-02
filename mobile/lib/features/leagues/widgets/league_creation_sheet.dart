import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/busy_filled_button.dart';
import 'package:qfl/features/leagues/leagues_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Открывает лист создания мини-лиги (§4.4).
Future<void> showLeagueCreationSheet(BuildContext context) =>
    showModalBottomSheet<void>(
      context: context,
      useSafeArea: true,
      isScrollControlled: true,
      builder: (context) => const _LeagueCreationSheet(),
    );

/// Создание мини-лиги: одно поле — имя.
///
/// Лист, а не экран, в отличие от вступления по коду: до создания лиги никто не
/// доводит ссылкой, а вступление обязано быть адресуемым — на этап 8 приходит
/// диплинк приглашения.
///
/// Длина имени на клиенте не проверяется — только пустота, как в форме
/// заведения команды: канон знает бэкенд (`max_length=64`), и вторая, более
/// грубая проверка отказывала бы там, где сервер принимает. Отказ по длине
/// приезжает не доменным кодом, а полем `fields: {"name": [...]}` готовым
/// текстом — поэтому он и читается первым.
class _LeagueCreationSheet extends ConsumerStatefulWidget {
  const _LeagueCreationSheet();

  @override
  ConsumerState<_LeagueCreationSheet> createState() =>
      _LeagueCreationSheetState();
}

class _LeagueCreationSheetState extends ConsumerState<_LeagueCreationSheet> {
  final _name = TextEditingController();
  bool _isBusy = false;
  ApiException? _failure;
  bool _isNameEmpty = false;

  @override
  void dispose() {
    _name.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return SafeArea(
      child: Padding(
        // Клавиатура поднимает лист вместе с полем: иначе поле ввода уезжает
        // под неё, и человек набирает имя, которого не видит.
        padding: EdgeInsets.fromLTRB(
          AppSpacing.lg,
          AppSpacing.lg,
          AppSpacing.lg,
          AppSpacing.lg + MediaQuery.viewInsetsOf(context).bottom,
        ),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            // Заголовок листа — заголовок и для скринридера, как в остальных.
            Semantics(
              header: true,
              child: Text(
                l10n.leagueCreateTitle,
                style: theme.textTheme.titleMedium,
              ),
            ),
            const SizedBox(height: AppSpacing.xs),
            Text(l10n.leagueCreateBody, style: theme.textTheme.bodySmall),
            const SizedBox(height: AppSpacing.lg),
            TextField(
              controller: _name,
              enabled: !_isBusy,
              autofocus: true,
              textInputAction: TextInputAction.done,
              decoration: InputDecoration(
                labelText: l10n.leagueNameLabel,
                errorText: _errorText(l10n),
              ),
              onChanged: (_) {
                if (_failure != null || _isNameEmpty) {
                  setState(() {
                    _failure = null;
                    _isNameEmpty = false;
                  });
                }
              },
              onSubmitted: (_) => _submit(),
            ),
            const SizedBox(height: AppSpacing.lg),
            BusyFilledButton(
              label: l10n.leagueCreateAction,
              isBusy: _isBusy,
              onPressed: _submit,
            ),
          ],
        ),
      ),
    );
  }

  /// Что показать под полем: проверку формы или отказ сервера.
  ///
  /// Пустое имя — не отказ сервера, и подделывать под него доменный код нельзя:
  /// подпись такому коду взять негде. Всё остальное — общий для всех форм
  /// приложения порядок (`formFieldError`).
  String? _errorText(AppL10n l10n) {
    if (_isNameEmpty) return l10n.leagueNameEmpty;
    return formFieldError(
      _failure,
      l10n,
      field: 'name',
      fallback: l10n.leagueCreateFailed,
    );
  }

  Future<void> _submit() async {
    if (_isBusy) return;

    final name = _name.text.trim();
    if (name.isEmpty) {
      setState(() => _isNameEmpty = true);
      return;
    }

    setState(() {
      _isBusy = true;
      _failure = null;
    });

    try {
      await ref.read(myLeaguesProvider.notifier).createLeague(name);
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _isBusy = false;
          _failure = error;
        });
      }
      return;
    }
    // Лист закрывается сам: созданная лига уже дописана в список, и код
    // приглашения человек видит в её строке — там, где он будет искать его и
    // в следующий раз.
    if (mounted) Navigator.of(context).pop();
  }
}
