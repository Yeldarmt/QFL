import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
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
            size: 48,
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
          FilledButton(
            onPressed: _isBusy ? null : _submit,
            child: Text(l10n.fantasyCreateTeamAction),
          ),
        ],
      ),
    );
  }

  /// Что показать под полем: проверку формы, подпись отказа или ничего.
  ///
  /// Доменный код показывается своим текстом (`team_exists` — «такое название
  /// уже занято»), всё остальное — общей подписью: «400» пользователю не
  /// говорит ничего.
  String? _errorText(AppL10n l10n) {
    if (_isNameEmpty) return l10n.fantasyTeamNameEmpty;
    // Сообщение сервера о самом поле идёт первым: оно конкретнее подписи кода
    // («не более 64 символов» против «неверный состав»), и `ApiDomainError`
    // без своего кода иначе схлопнулся бы в общую подпись.
    if (_failure.fieldMessage('name') case final message?) return message;
    return switch (_failure) {
      final ApiDomainError error => error.label(l10n),
      final ApiException _ => l10n.fantasyCreateTeamFailed,
      null => null,
    };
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
