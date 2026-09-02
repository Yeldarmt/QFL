import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/busy_filled_button.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Заведение команды: первое, что видит новый игрок.
///
/// Форма, а не сообщение об ошибке: `GET /my-team/` отдаёт 404 всем, у кого
/// команды ещё нет (`views.py:88-92`), и показать здесь «не найдено» значило
/// бы объявить сбоем ровно то состояние, с которого начинают все.
///
/// Длина имени на клиенте не проверяется — только пустота. Канон знает
/// бэкенд (`max_length=64`), и вторая, более грубая проверка отказывала бы
/// там, где сервер принимает. Отказ по длине приезжает НЕ доменным кодом:
/// `TeamNameSerializer` — обычный `ModelSerializer`, и его валидатор попадает
/// в конверт как `fields: {"name": [...]}` готовым текстом. Поэтому форма
/// читает `fieldMessage('name')` раньше подписи кода — иначе человек увидел
/// бы «что-то пошло не так» вместо объяснения сервера.
class TeamCreationForm extends ConsumerStatefulWidget {
  /// Создаёт форму заведения команды.
  const TeamCreationForm({super.key});

  @override
  ConsumerState<TeamCreationForm> createState() => _TeamCreationFormState();
}

class _TeamCreationFormState extends ConsumerState<TeamCreationForm> {
  final _name = TextEditingController();
  bool _isBusy = false;
  ApiException? _failure;
  // Пустое имя — не отказ сервера, и подделывать под него доменный код нельзя:
  // подпись такому коду взять негде, и пользователь увидел бы «что-то пошло
  // не так» вместо «введите название».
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

    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.xxl),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Icon(
            Icons.groups_outlined,
            size: AppSizes.emptyStateIcon,
            color: theme.colorScheme.onSurfaceVariant,
          ),
          const SizedBox(height: AppSpacing.lg),
          Text(
            l10n.fantasyCreateTeamTitle,
            textAlign: TextAlign.center,
            style: theme.textTheme.titleMedium,
          ),
          const SizedBox(height: AppSpacing.sm),
          Text(
            l10n.fantasyCreateTeamBody,
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall,
          ),
          const SizedBox(height: AppSpacing.xl),
          TextField(
            controller: _name,
            enabled: !_isBusy,
            textInputAction: TextInputAction.done,
            decoration: InputDecoration(
              labelText: l10n.fantasyTeamNameLabel,
              errorText: _errorText(l10n),
            ),
            onChanged: (_) {
              // Отказ снимается на первом же изменении: он относился к
              // прежнему имени, и висеть над исправленным ему незачем.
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
          // `BusyFilledButton`, как в двух соседних формах: обычная кнопка
          // на время запроса просто гаснет, и человек не видит, идёт ли
          // отправка. Из трёх форм с одним полем эта осталась последней.
          BusyFilledButton(
            label: l10n.fantasyCreateTeamAction,
            isBusy: _isBusy,
            onPressed: _submit,
          ),
        ],
      ),
    );
  }

  /// Что показать под полем: проверку формы, подпись отказа или ничего.
  ///
  /// Порядок разбора отказа — общий для всех форм приложения
  /// (`formFieldError`): сообщение сервера о самом поле, потом подпись
  /// доменного кода, потом общая. Пустое имя проверяет сама форма — отказа
  /// сервера на него нет.
  String? _errorText(AppL10n l10n) {
    if (_isNameEmpty) return l10n.fantasyTeamNameEmpty;
    return formFieldError(
      _failure,
      l10n,
      field: 'name',
      fallback: l10n.fantasyCreateTeamFailed,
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
      await ref.read(myTeamProvider.notifier).createTeam(name);
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _isBusy = false;
          _failure = error;
        });
      }
      return;
    }
    // Успех состояние формы не снимает: провайдер уже отдал команду, и экран
    // на следующем кадре показывает поле вместо этой формы.
  }
}
