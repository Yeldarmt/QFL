import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Показывает [child] владельцу аккаунта, остальным — приглашение войти.
///
/// Подменяется только содержимое таба: заголовок и нижняя навигация остаются
/// на месте, и пользователь уходит в «Матчи» одним касанием. Полноэкранный
/// редирект на вход был бы дешевле в коде и дороже в поведении — на этапе 8
/// стартовым экраном становится `/fantasy` (§8), и тогда логин встречал бы
/// каждый первый запуск, отрезая справочную часть, которая по §4.5 обязана
/// работать без аккаунта.
class AccountGuard extends ConsumerWidget {
  /// Закрывает [child] требованием аккаунта.
  const AccountGuard({required this.child, super.key});

  /// Содержимое для того, кто вошёл.
  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) =>
      ref.watch(sessionProvider) ? child : const _AccountRequiredView();
}

class _AccountRequiredView extends StatelessWidget {
  const _AccountRequiredView();

  @override
  Widget build(BuildContext context) {
    final l10n = AppL10n.of(context);

    return StatusView(
      icon: Icons.lock_outline,
      title: l10n.accountRequiredTitle,
      body: l10n.accountRequiredBody,
      // `push`, а не `go`: вход открывается поверх таба, и после него
      // пользователь возвращается туда, откуда его отправили, — а не на
      // стартовый экран.
      action: FilledButton(
        onPressed: () => context.push(AppRoutes.signIn),
        child: Text(l10n.accountRequiredAction),
      ),
    );
  }
}
