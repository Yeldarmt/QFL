import 'package:flutter/material.dart';
import 'package:qfl/core/widgets/coming_soon_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Вход по номеру телефона; форма собирается на этапе 3 недели 6.
///
/// Роут заводится уже сейчас, вместе с требованием аккаунта: кнопка «Войти»
/// должна вести хоть куда-то с первого дня, иначе состояние «нужен аккаунт»
/// оказывается тупиком. Заглушка меняется на экран, а навигация к нему и
/// возврат обратно работают и проверены.
class SignInScreen extends StatelessWidget {
  /// Создаёт экран входа.
  const SignInScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(AppL10n.of(context).signInTitle)),
        body: const ComingSoonView(icon: Icons.login_outlined),
      );
}
