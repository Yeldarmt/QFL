import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/auth/account_guard.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/busy_filled_button.dart';
import 'package:qfl/features/leagues/leagues_providers.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Вступление в мини-лигу по коду приглашения (§4.4).
///
/// Экран, а не модальный лист, и это решение kickoff этапа 7: на этапе 8 сюда
/// приходит диплинк приглашения (`/leagues/join/:code`), а лист, достижимый
/// только из списка лиг, заставил бы этап 8 писать второй вход в то же
/// действие. По этой же причине код принимается параметром [code] — ссылка
/// подставляет его сама, и человеку остаётся подтвердить.
class JoinLeagueScreen extends StatelessWidget {
  /// Создаёт экран вступления; [code] подставляется ссылкой-приглашением.
  const JoinLeagueScreen({this.code, super.key});

  /// Код из ссылки; `null` — код набирают руками.
  final String? code;

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: Text(AppL10n.of(context).leagueJoinTitle)),
    // Вступление требует аккаунта: без него сервер не знает, чью команду
    // вписывать. Гость проходит вход и возвращается сюда же — `AccountGuard`
    // открывает его через `push`.
    body: AccountGuard(child: _JoinForm(code: code)),
  );
}

class _JoinForm extends ConsumerStatefulWidget {
  const _JoinForm({required this.code});

  final String? code;

  @override
  ConsumerState<_JoinForm> createState() => _JoinFormState();
}

class _JoinFormState extends ConsumerState<_JoinForm> {
  late final TextEditingController _code = TextEditingController(
    text: widget.code ?? '',
  );
  bool _isBusy = false;
  ApiException? _failure;
  bool _isCodeEmpty = false;

  @override
  void dispose() {
    _code.dispose();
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
            Icons.vpn_key_outlined,
            size: AppSizes.emptyStateIcon,
            color: theme.colorScheme.onSurfaceVariant,
          ),
          const SizedBox(height: AppSpacing.lg),
          Text(
            l10n.leagueJoinBody,
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall,
          ),
          const SizedBox(height: AppSpacing.xl),
          TextField(
            controller: _code,
            enabled: !_isBusy,
            autofocus: widget.code == null,
            // Алфавит кода — только заглавные (`INVITE_CODE_ALPHABET`), и
            // подсказка клавиатуре дешевле переписывания ввода: сам код
            // приводит к верхнему регистру сервер, а маска на клиенте — это
            // ровно тот приём, от которого отказались в поле телефона.
            textCapitalization: TextCapitalization.characters,
            textInputAction: TextInputAction.done,
            decoration: InputDecoration(
              labelText: l10n.leagueCodeLabel,
              errorText: _errorText(l10n),
            ),
            onChanged: (_) {
              if (_failure != null || _isCodeEmpty) {
                setState(() {
                  _failure = null;
                  _isCodeEmpty = false;
                });
              }
            },
            onSubmitted: (_) => _submit(),
          ),
          const SizedBox(height: AppSpacing.lg),
          BusyFilledButton(
            label: l10n.leagueJoinAction,
            isBusy: _isBusy,
            onPressed: _submit,
          ),
        ],
      ),
    );
  }

  /// Что показать под полем: проверку формы или подпись отказа сервера.
  ///
  /// Все три отказа §4.4 имеют свои подписи с этапа 1 — несуществующий код,
  /// код чужой серии и полная лига, — и показываются здесь, а не общим
  /// «что-то пошло не так»: человек с кодом от прошлой серии иначе искал бы
  /// опечатку там, где её нет.
  ///
  /// Поле названо `code` не для красоты: у сериализатора вступления есть и
  /// обычный валидатор длины, и его отказ приезжает полем, а не доменным
  /// кодом — общий порядок разбора держит `formFieldError`.
  String? _errorText(AppL10n l10n) {
    if (_isCodeEmpty) return l10n.leagueCodeEmpty;
    return formFieldError(
      _failure,
      l10n,
      field: 'code',
      fallback: l10n.leagueJoinFailed,
    );
  }

  Future<void> _submit() async {
    if (_isBusy) return;

    final code = _code.text.trim();
    if (code.isEmpty) {
      setState(() => _isCodeEmpty = true);
      return;
    }

    setState(() {
      _isBusy = true;
      _failure = null;
    });

    try {
      await ref.read(myLeaguesProvider.notifier).joinLeague(
            code,
            // Код, подставленный ссылкой, отличает переход по приглашению от
            // набранного руками: экран — единственное место, где это ещё
            // известно.
            via: widget.code == null
                ? LeagueJoinSource.code
                : LeagueJoinSource.link,
          );
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _isBusy = false;
          _failure = error;
        });
      }
      return;
    }
    if (!mounted) return;
    // Возврат в список, а не в таблицу новой лиги: человек, вступивший по
    // ссылке из чата, попадает туда, где увидит и её, и остальные свои лиги.
    // `pop` вернул бы на экран, с которого пришли, а диплинк холодного старта
    // приходит вообще без предыдущего экрана.
    context.go(AppRoutes.leagues);
  }
}
