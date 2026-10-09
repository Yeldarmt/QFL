import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/l10n/error_labels.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/time/countdown.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/features/auth/sign_in_controller.dart';
import 'package:qfl/l10n/app_l10n.dart';
import 'package:sign_in_with_apple/sign_in_with_apple.dart';

/// Вход по номеру телефона: номер, затем код из SMS (§4.5).
///
/// Экран живёт поверх оболочки и открывается требованием аккаунта, поэтому
/// закрывается он `pop` — пользователь возвращается в тот таб, из которого
/// пришёл, а не на стартовый экран.
///
/// Под вводом номера — сторонние входы: Apple (только iOS) и Telegram
/// (неделя 12). Обе кнопки включает сервер через `/config/`
/// (`appleSignInAvailableProvider`, `telegramSignInAvailableProvider`), а не
/// флаг сборки: серверную переменную сборочный флаг не видит, и кнопка против
/// сервера без ключей вела бы в ошибку конфигурации по нажатию (грабля
/// недели 6, `accounts.W001`).
class SignInScreen extends ConsumerWidget {
  /// Создаёт экран входа.
  const SignInScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final stage = ref.watch(signInProvider).stage;

    return Scaffold(
      appBar: AppBar(title: Text(AppL10n.of(context).signInTitle)),
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(AppSpacing.lg),
          children: [
            switch (stage) {
              // Ключ по шагу: у шагов свои поля ввода, и без него Flutter
              // переиспользовал бы состояние поля номера под поле кода.
              SignInStage.phone => const _PhoneStep(key: ValueKey('phone')),
              SignInStage.code => const _CodeStep(key: ValueKey('code')),
            },
          ],
        ),
      ),
    );
  }
}

/// Первый шаг: номер телефона.
class _PhoneStep extends ConsumerStatefulWidget {
  const _PhoneStep({super.key});

  @override
  ConsumerState<_PhoneStep> createState() => _PhoneStepState();
}

class _PhoneStepState extends ConsumerState<_PhoneStep> {
  late final _phone = TextEditingController(
    // Возврат с шага кода не заставляет набирать номер заново.
    text: ref.read(signInProvider).phone,
  );

  @override
  void dispose() {
    _phone.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final state = ref.watch(signInProvider);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          controller: _phone,
          autofocus: true,
          keyboardType: TextInputType.phone,
          // Подсказка платформе, что в поле ждут телефон: iOS и Android
          // предлагают номер владельца устройства из своих настроек.
          autofillHints: const [AutofillHints.telephoneNumber],
          textInputAction: TextInputAction.done,
          decoration: InputDecoration(
            labelText: l10n.signInPhoneLabel,
            hintText: l10n.signInPhoneHint,
            helperText: l10n.signInPhoneHelp,
            // Сообщение сервера о самом поле — под полем, а не общей
            // подписью: `fields` бэкенд отдаёт готовым текстом (§11,
            // решение kickoff этапа 1).
            errorText: state.failure.fieldMessage('phone'),
          ),
          // Ввод обновляет состояние кнопки: пустое поле отправлять нечем.
          onChanged: (_) => setState(() {}),
          onSubmitted: (_) => _submit(),
        ),
        const SizedBox(height: AppSpacing.lg),
        _FailureText(state.failure, field: 'phone'),
        FilledButton(
          // Формат номера на клиенте НЕ проверяется: канон знает бэкенд
          // (`apps/accounts/phone.py`), и вторая проверка здесь отказывала бы
          // абоненту нового операторского кода раньше, чем до него дойдёт
          // нормализация. Пустое поле — не про формат: отправлять нечего.
          onPressed: state.isBusy || _phone.text.trim().isEmpty
              ? null
              : _submit,
          child: Text(l10n.signInRequestCode),
        ),
        const _ExternalSignIn(),
      ],
    );
  }

  Future<void> _submit() async {
    final phone = _phone.text.trim();
    if (phone.isEmpty) return;
    await ref.read(signInProvider.notifier).requestCode(phone);
  }
}

/// Второй шаг: код из SMS.
class _CodeStep extends ConsumerStatefulWidget {
  const _CodeStep({super.key});

  @override
  ConsumerState<_CodeStep> createState() => _CodeStepState();
}

class _CodeStepState extends ConsumerState<_CodeStep> {
  final _code = TextEditingController();

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final state = ref.watch(signInProvider);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(l10n.signInCodeTitle, style: theme.textTheme.titleMedium),
        const SizedBox(height: AppSpacing.sm),
        // Номер показывается тем, что ввёл пользователь: канонический вид
        // бэкенд намеренно не возвращает (202 без тела) — ответ не должен
        // подтверждать, что такой номер существует.
        Text(
          l10n.signInCodeSentTo(state.phone),
          style: theme.textTheme.bodySmall,
        ),
        const SizedBox(height: AppSpacing.lg),
        TextField(
          controller: _code,
          autofocus: true,
          keyboardType: TextInputType.number,
          // Автоподстановка кода из SMS: iOS предлагает его над клавиатурой,
          // Android — через SMS Retriever.
          autofillHints: const [AutofillHints.oneTimeCode],
          inputFormatters: [
            FilteringTextInputFormatter.digitsOnly,
            LengthLimitingTextInputFormatter(smsCodeLength),
          ],
          decoration: InputDecoration(
            labelText: l10n.signInCodeLabel,
            errorText: state.failure.fieldMessage('code'),
          ),
          onChanged: (_) => setState(() {}),
          onSubmitted: (_) => _submit(),
        ),
        const SizedBox(height: AppSpacing.lg),
        _FailureText(state.failure, field: 'code'),
        FilledButton(
          // Непустое поле, а не ровно шесть цифр: фиксированный код для ревью
          // App Store бывает короче, а канон длины — на бэкенде.
          onPressed: state.isBusy || _code.text.isEmpty ? null : _submit,
          child: Text(l10n.signInSubmit),
        ),
        const SizedBox(height: AppSpacing.sm),
        _ResendButton(availableAt: state.resendAvailableAt),
        TextButton(
          // Возврат к номеру — своей кнопкой, а не системным «назад»: тот
          // закрыл бы весь экран входа и вернул пользователя в таб.
          onPressed: state.isBusy
              ? null
              : ref.read(signInProvider.notifier).changePhone,
          child: Text(l10n.signInChangePhone),
        ),
      ],
    );
  }

  Future<void> _submit() async {
    if (_code.text.isEmpty) return;
    final signedIn = await ref
        .read(signInProvider.notifier)
        .submitCode(
          _code.text,
        );
    // Поле НЕ очищается при отказе: человек видит, что именно он набрал, и
    // правит одну цифру вместо повторного ввода всего кода.
    if (signedIn && mounted) context.pop();
  }
}

/// Кнопка повторной отправки с обратным отсчётом.
///
/// Отдельным виджетом из-за таймера: пересобирать раз в секунду нужно только
/// её подпись, а не форму целиком с полями ввода.
class _ResendButton extends ConsumerStatefulWidget {
  const _ResendButton({required this.availableAt});

  /// Момент, до которого повтор заблокирован; `null` — разрешён сразу.
  final DateTime? availableAt;

  @override
  ConsumerState<_ResendButton> createState() => _ResendButtonState();
}

class _ResendButtonState extends ConsumerState<_ResendButton> {
  Timer? _ticker;

  @override
  void initState() {
    super.initState();
    _syncTicker();
  }

  @override
  void didUpdateWidget(_ResendButton oldWidget) {
    super.didUpdateWidget(oldWidget);
    if (oldWidget.availableAt != widget.availableAt) _syncTicker();
  }

  @override
  void dispose() {
    _ticker?.cancel();
    super.dispose();
  }

  /// Тикает только пока идёт пауза: таймер поверх разблокированной кнопки —
  /// это пересборка раз в секунду до конца жизни экрана.
  void _syncTicker() {
    _ticker?.cancel();
    if (_remaining() == Duration.zero) return;
    _ticker = Timer.periodic(const Duration(seconds: 1), (_) {
      if (_remaining() == Duration.zero) _ticker?.cancel();
      setState(() {});
    });
  }

  Duration _remaining() {
    final availableAt = widget.availableAt;
    if (availableAt == null) return Duration.zero;
    return remainingUntil(availableAt, ref.read(clockProvider)());
  }

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);
    final isBusy = ref.watch(signInProvider).isBusy;
    final left = _remaining();

    return TextButton(
      onPressed: isBusy || left > Duration.zero
          ? null
          : ref.read(signInProvider.notifier).resendCode,
      child: Text(
        left > Duration.zero
            // Секунды вверх: 0,2 с остатка — это ещё «одна секунда», а не
            // ноль на кнопке, которая пока не нажимается.
            ? l10n.signInResendIn((left.inMilliseconds / 1000).ceil())
            : l10n.signInResend,
      ),
    );
  }
}

/// Сторонние входы — Apple и Telegram (§4.5).
///
/// Стоят ПОД входом по номеру, а не над ним: основной способ в Казахстане —
/// телефон (§4.5), и сторонние входы здесь альтернатива, а не замена. Между
/// собой Apple первым: App Store (4.8) требует предлагать его не менее
/// заметно, чем другие сторонние входы. Ни одного не показано — блока нет
/// вовсе, вместе с разделителем.
class _ExternalSignIn extends ConsumerWidget {
  const _ExternalSignIn();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final apple = ref.watch(appleSignInAvailableProvider);
    final telegram = ref.watch(telegramSignInAvailableProvider);
    if (!apple && !telegram) return const SizedBox.shrink();

    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);
    final state = ref.watch(signInProvider);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // Отбивка руками, а не идиомой репо `Divider(height: AppSpacing.xl)`:
        // ту высоту `Divider` держит сам, а здесь полосу разрывает подпись,
        // и высоту строки задаёт уже она — заданная дивайдеру высота в `Row`
        // ничего не отбила бы. Зазор `md`, а не `lg`: `lg` — поля экрана, а
        // это расстояние между смысловыми блоками, и в сумме со строкой
        // подписи выходит примерно те же 24 pt, что даёт идиома.
        const SizedBox(height: AppSpacing.md),
        Row(
          children: [
            const Expanded(child: Divider()),
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: AppSpacing.sm),
              child: Text(l10n.signInOr, style: theme.textTheme.bodySmall),
            ),
            const Expanded(child: Divider()),
          ],
        ),
        const SizedBox(height: AppSpacing.md),
        if (state.externalFailed case final failed?)
          _FailureLine(switch (failed) {
            ExternalSignIn.apple => l10n.signInAppleFailed,
            ExternalSignIn.telegram => l10n.signInTelegramFailed,
          }),
        if (apple) ...[
          // Кнопка из плагина, а не своя: логотип и цвета Apple задаёт сам
          // (HIG), и рисовать их в `core/theme/` значило бы копировать чужой
          // знак. Своё здесь — текст из ARB, высота и скругление из шкалы.
          SignInWithAppleButton(
            text: l10n.signInWithApple,
            height: AppSizes.buttonHeight,
            borderRadius: BorderRadius.circular(AppRadius.md),
            style: theme.brightness == Brightness.dark
                ? SignInWithAppleButtonStyle.white
                : SignInWithAppleButtonStyle.black,
            onPressed: state.isBusy
                ? null
                : () => _signIn(
                    context,
                    ref.read(signInProvider.notifier).signInWithApple,
                  ),
          ),
          if (telegram) const SizedBox(height: AppSpacing.sm),
        ],
        if (telegram)
          OutlinedButton.icon(
            onPressed: state.isBusy
                ? null
                : () => _signIn(
                    context,
                    ref.read(signInProvider.notifier).signInWithTelegram,
                  ),
            // Значок из шрифта Material Icons, а не картинка: это
            // лицензированный Google глиф Telegram, уже встроенный в шрифт,
            // которым нарисованы все остальные иконки приложения, — не
            // логотип, скачанный со стороннего сайта, и §11 (свои ассеты
            // чужих сервисов в репозиторий не класть) здесь ни при чём. Тот же
            // приём, что и в `ExternalLinkButton`.
            icon: const Icon(Icons.telegram, size: AppSpacing.lg),
            label: Text(l10n.signInWithTelegram),
          ),
      ],
    );
  }

  Future<void> _signIn(
    BuildContext context,
    Future<bool> Function() signIn,
  ) async {
    final signedIn = await signIn();
    // Экран закрывается тем же `pop`, что и после кода из SMS: он открыт
    // поверх таба, и человек возвращается туда, откуда пришёл.
    if (signedIn && context.mounted) context.pop();
  }
}

/// Готовая строка отказа: цвет, кегль и отступ — одни на оба способа входа.
///
/// Рисует ТОЛЬКО переданный текст. Что именно сказать пользователю по отказу
/// бэкенда, решает [_FailureText] — он же этой строкой и печатает.
class _FailureLine extends StatelessWidget {
  const _FailureLine(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.only(bottom: AppSpacing.md),
      child: Text(
        text,
        style: theme.textTheme.bodyMedium?.copyWith(
          color: theme.colorScheme.error,
        ),
      ),
    );
  }
}

/// Выбор подписи по отказу бэкенда; для отказа по полю — пусто, его
/// показывает само поле ввода.
class _FailureText extends StatelessWidget {
  const _FailureText(this.failure, {required this.field});

  /// Отказ последней попытки.
  final ApiException? failure;

  /// Поле, чьё сообщение уже показано в самом поле ввода.
  final String field;

  @override
  Widget build(BuildContext context) {
    final failure = this.failure;
    if (failure == null || failure.fieldMessage(field) != null) {
      return const SizedBox.shrink();
    }

    final l10n = AppL10n.of(context);

    return _FailureLine(
      switch (failure) {
        // Отказ по правилу назван кодом — подпись к нему есть в ARB.
        final ApiDomainError refusal => refusal.label(l10n),
        // Помочь может сам пользователь, поэтому случай отделён от прочих.
        ApiUnavailable() || ApiTimeout() => l10n.offlineTitle,
        _ => l10n.signInFailed,
      },
    );
  }
}
