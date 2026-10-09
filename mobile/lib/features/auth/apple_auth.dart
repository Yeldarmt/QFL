import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:sign_in_with_apple/sign_in_with_apple.dart';

/// Нативный вход через Apple, спрятанный за узким интерфейсом.
///
/// Устроен как `TelegramAuth` и по той же причине: контроллер входа не знает
/// про плагин, а в виджет-тесте нативное окно Apple не поднимается — его
/// заменяет двойник с отменой, отказом или готовым токеном.
///
/// Наружу отдаётся только identity-токен: бэкенд проверяет его подпись
/// публичными ключами Apple и ищет аккаунт по `sub` (`apps/accounts/apple.py`).
/// Ни имени, ни почты, ни кода авторизации он не принимает, поэтому и
/// скоупов здесь не просится — согласие «на будущее» §11 запрещает.
// ignore: one_member_abstracts
abstract interface class AppleAuth {
  /// Провести человека через системное окно Apple и вернуть identity-токен.
  ///
  /// `null` — вход отменён самим человеком; это не ошибка. Любая другая
  /// неудача — [AppleSignInFailed].
  Future<String?> identityToken();
}

/// Вход не состоялся не по воле человека: сеть, система или сам Apple.
///
/// Причина пользователю не показывается — ему от любой из них нужно одно:
/// повторить или войти по номеру. Она остаётся в [message] для живого
/// прогона.
class AppleSignInFailed implements Exception {
  /// Создаёт отказ с техническим описанием [message].
  const AppleSignInFailed(this.message);

  /// Что сказал плагин. Пользователю не показывается.
  final String message;

  @override
  String toString() => 'AppleSignInFailed($message)';
}

/// Вход через системный `AuthenticationServices`, обёрнутый плагином
/// `sign_in_with_apple`.
class PluginAppleAuth implements AppleAuth {
  /// Создаёт вход поверх плагина.
  const PluginAppleAuth();

  @override
  Future<String?> identityToken() async {
    try {
      final credential = await SignInWithApple.getAppleIDCredential(
        scopes: const [],
      );
      // Токен в ответе необязателен только по типу плагина: iOS отдаёт его
      // при каждом успешном входе. Пустой ответ — сбой, а не отмена.
      return credential.identityToken ??
          (throw const AppleSignInFailed('identityToken is null'));
    } on SignInWithAppleAuthorizationException catch (error) {
      if (error.code == AuthorizationErrorCode.canceled) return null;
      throw AppleSignInFailed('${error.code.name}: ${error.message}');
    } on SignInWithAppleException catch (error) {
      throw AppleSignInFailed('$error');
    }
  }
}

/// Вход через Apple, которым пользуется контроллер экрана входа.
final appleAuthProvider = Provider<AppleAuth>(
  (ref) => const PluginAppleAuth(),
);
