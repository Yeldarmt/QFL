import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/features/auth/apple_auth.dart';
import 'package:sign_in_with_apple/sign_in_with_apple.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

const _configPath = '/api/v1/config/';
const _applePath = '/api/v1/auth/apple/';
const _mePath = '/api/v1/me/';
const _sdkFailed =
    'Apple арқылы кіру сәтсіз аяқталды. Қайталап көріңіз немесе нөмір арқылы '
    'кіріңіз';

/// Двойник системного окна Apple: в виджет-тесте оно не поднимается.
class _FakeAppleAuth implements AppleAuth {
  _FakeAppleAuth({this.failure, this.cancel = false});

  /// Токен, который «вернул» Apple.
  static const token = 'apple.identity.token';

  /// Отказ системы, если вход должен сорваться не по воле человека.
  final AppleSignInFailed? failure;

  /// Человек закрыл окно Apple сам.
  final bool cancel;

  @override
  Future<String?> identityToken() async {
    if (failure != null) throw failure!;
    return cancel ? null : token;
  }
}

/// Бэкенд, у которого вход через Apple включён и успешен.
FakeBackend _backend({bool enabled = true}) => FakeBackend({
  _configPath: config(appleSignInEnabled: enabled),
  _applePath: {'access': 'a1', 'refresh': 'r1'},
  _mePath: me(displayName: null),
});

/// Доходит до экрана входа из таба фэнтези — тем же путём, что и пользователь.
Future<void> _openSignIn(WidgetTester tester) async {
  await tester.tap(find.text('Фэнтези').last);
  await tester.pumpAndSettle();
  await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
  await tester.pumpAndSettle();
}

String _location(WidgetTester tester) {
  final context = tester.element(find.byType(Scaffold).first);
  return GoRouter.of(context).state.uri.toString();
}

/// Тело теста на iPhone.
///
/// Сброс платформы — до конца тела, а не в `addTearDown`: фреймворк сверяет
/// отладочные переменные раньше, чем доходит до уборки.
Future<void> _onIos(Future<void> Function() body) async {
  debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
  try {
    await body();
  } finally {
    debugDefaultTargetPlatformOverride = null;
  }
}

void main() {
  group('кнопку показывает сервер, а платформу решает клиент', () {
    testWidgets('сервер без идентификатора Apple — кнопки нет', (tester) async {
      // Так отвечает бэкенд с пустым `QFL_APPLE_CLIENT_IDS`: вход вернул бы
      // ошибку конфигурации (`accounts.W001`).
      await _onIos(() async {
        await pumpApp(tester, backend: _backend(enabled: false));
        await _openSignIn(tester);

        expect(find.byType(SignInWithAppleButton), findsNothing);
        // Сторонних входов нет вовсе — и разделителя «немесе» тоже.
        expect(find.text('немесе'), findsNothing);
      });
    });

    testWidgets('на Android кнопки нет, даже если сервер включил', (
      tester,
    ) async {
      // В виджет-тестах платформа и так Android.
      await pumpApp(tester, backend: _backend());
      await _openSignIn(tester);

      expect(find.byType(SignInWithAppleButton), findsNothing);
    });

    testWidgets('на iPhone кнопка есть, под входом по номеру', (tester) async {
      await _onIos(() async {
        await pumpApp(tester, backend: _backend());
        await _openSignIn(tester);

        expect(find.text('Apple арқылы кіру'), findsOneWidget);
        // Основной способ остаётся выше и не заменён.
        final phone = tester.getTopLeft(
          find.widgetWithText(FilledButton, 'Кодты жіберу'),
        );
        final apple = tester.getTopLeft(find.byType(SignInWithAppleButton));
        expect(phone.dy, lessThan(apple.dy));
      });
    });
  });

  group('вход через Apple', () {
    testWidgets('токен уходит на бэкенд, и экран закрывается', (tester) async {
      await _onIos(() async {
        final backend = _backend();
        await pumpApp(
          tester,
          backend: backend,
          overrides: [appleAuthProvider.overrideWithValue(_FakeAppleAuth())],
        );
        await _openSignIn(tester);

        await tester.tap(find.byType(SignInWithAppleButton));
        await tester.pumpAndSettle();

        expect(
          lastBody(backend, _applePath)['identity_token'],
          _FakeAppleAuth.token,
        );
        expect(_location(tester), '/fantasy');
        expect(find.text('Аккаунт қажет'), findsNothing);
      });
    });

    testWidgets('человек закрыл окно Apple — молча, без ошибки', (
      tester,
    ) async {
      await _onIos(() async {
        final backend = _backend();
        await pumpApp(
          tester,
          backend: backend,
          overrides: [
            appleAuthProvider.overrideWithValue(_FakeAppleAuth(cancel: true)),
          ],
        );
        await _openSignIn(tester);

        await tester.tap(find.byType(SignInWithAppleButton));
        await tester.pumpAndSettle();

        expect(backend.requestsTo(_applePath), 0);
        expect(find.textContaining('сәтсіз'), findsNothing);
        expect(_location(tester), '/sign-in');
        // Кнопка снова нажимается.
        expect(
          tester
              .widget<SignInWithAppleButton>(
                find.byType(SignInWithAppleButton),
              )
              .onPressed,
          isNotNull,
        );
      });
    });

    testWidgets('сорвалась система — своя подпись, вход по номеру доступен', (
      tester,
    ) async {
      await _onIos(() async {
        final backend = _backend();
        await pumpApp(
          tester,
          backend: backend,
          overrides: [
            appleAuthProvider.overrideWithValue(
              _FakeAppleAuth(failure: const AppleSignInFailed('failed: x')),
            ),
          ],
        );
        await _openSignIn(tester);

        await tester.tap(find.byType(SignInWithAppleButton));
        await tester.pumpAndSettle();

        expect(find.text(_sdkFailed), findsOneWidget);
        expect(backend.requestsTo(_applePath), 0);
        // Поле номера на месте — второй путь не заблокирован отказом Apple.
        expect(find.byType(TextField), findsOneWidget);
      });
    });

    testWidgets('бэкенд не принял токен — подпись по машинному коду', (
      tester,
    ) async {
      await _onIos(() async {
        final backend = _backend()
          ..responses[_applePath] = refusal('apple_token_invalid')
          ..statuses[_applePath] = [400];
        await pumpApp(
          tester,
          backend: backend,
          overrides: [appleAuthProvider.overrideWithValue(_FakeAppleAuth())],
        );
        await _openSignIn(tester);

        await tester.tap(find.byType(SignInWithAppleButton));
        await tester.pumpAndSettle();

        expect(find.text('Apple арқылы кіру сәтсіз аяқталды'), findsOneWidget);
        expect(_location(tester), '/sign-in');
      });
    });
  });
}
