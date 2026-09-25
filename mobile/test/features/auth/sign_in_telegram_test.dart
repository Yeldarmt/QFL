import 'dart:convert';

import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/features/auth/telegram_auth.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

const _configPath = '/api/v1/config/';
const _telegramPath = '/api/v1/auth/telegram/';
const _mePath = '/api/v1/me/';
const _button = 'Telegram арқылы кіру';

/// Client ID бота, как его отдаёт `/config/` (боевой — из BotFather).
const _clientId = '8781021150';

/// Двойник нативного входа: настоящий SDK в виджет-тесте не поднимается.
class _FakeTelegramAuth implements TelegramAuth {
  _FakeTelegramAuth({this.failure, this.cancel = false});

  /// Токен, который «вернул» Telegram.
  static const token = 'tg.id.token';

  /// Отказ SDK, если вход должен сорваться не по воле человека.
  final TelegramSignInFailed? failure;

  /// Человек закрыл окно Telegram сам.
  final bool cancel;

  /// С каким Client ID нас позвали — его клиент обязан взять из `/config/`.
  String? askedClientId;

  @override
  Future<String?> idToken({required String clientId}) async {
    askedClientId = clientId;
    if (failure != null) throw failure!;
    return cancel ? null : token;
  }
}

/// Бэкенд, у которого вход через Telegram разрешён и успешен.
FakeBackend _backend({
  String clientId = _clientId,
  List<String> platforms = const ['android'],
}) =>
    FakeBackend({
      _configPath: config(
        telegramClientId: clientId,
        telegramSignInPlatforms: platforms,
      ),
      _telegramPath: {'access': 'a1', 'refresh': 'r1'},
      _mePath: me(phone: '+77012345678', displayName: null),
    });

/// Конверт отказа, как его собирает `config/exceptions.py`.
Map<String, Object?> _refusal(String code) => {
      'code': code,
      'detail': 'Текст для логов, пользователю не показывается.',
      'fields': null,
    };

/// Доходит до экрана входа из таба фэнтези — тем же путём, что и пользователь.
Future<void> _openSignIn(WidgetTester tester) async {
  await tester.tap(find.text('Фэнтези').last);
  await tester.pumpAndSettle();
  await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
  await tester.pumpAndSettle();
}

Map<String, Object?> _lastBody(FakeBackend backend, String path) {
  final request = backend.requests.lastWhere((request) => request.path == path);
  final data = request.data;
  return (data is String ? jsonDecode(data) : data) as Map<String, Object?>;
}

String _location(WidgetTester tester) {
  final context = tester.element(find.byType(Scaffold).first);
  return GoRouter.of(context).state.uri.toString();
}

void main() {
  group('кнопку показывает сервер, а не сборка', () {
    // Прямое следствие грабли недели 6: серверную переменную сборочный флаг не
    // видит, и кнопка, показанная на догадке, ведёт в ошибку конфигурации.
    testWidgets('платформы не названы — кнопки нет', (tester) async {
      // Так отвечает бэкенд без `QFL_TELEGRAM_CLIENT_ID`.
      await pumpApp(tester, backend: _backend(clientId: '', platforms: []));
      await _openSignIn(tester);

      expect(find.textContaining('Telegram'), findsNothing);
    });

    testWidgets(
        'сервер без Client ID — кнопки нет, даже если платформа названа',
        (tester) async {
      // Критерий приёмки: без Client ID вход не работает нигде, и предлагать
      // его нельзя ни на одной платформе.
      await pumpApp(tester, backend: _backend(clientId: ''));
      await _openSignIn(tester);

      expect(find.textContaining('Telegram'), findsNothing);
    });

    testWidgets('на iPhone кнопки нет', (tester) async {
      // Критерий приёмки: нативный вход для iOS в BotFather не зарегистрирован
      // — там требуется Team ID из учётки Apple Developer, которой нет. Сервер
      // называет только Android, и клиент обязан сверять платформу, а не
      // показывать кнопку всем подряд.
      debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
      try {
        await pumpApp(tester, backend: _backend());
        await _openSignIn(tester);

        expect(find.textContaining('Telegram'), findsNothing);
      } finally {
        // Сброс до конца тела теста, а не в `addTearDown`: фреймворк сверяет
        // отладочные переменные раньше, чем доходит до уборки.
        debugDefaultTargetPlatformOverride = null;
      }
    });

    testWidgets('на Android кнопка есть', (tester) async {
      // Платформу подменять не нужно: в виджет-тестах `defaultTargetPlatform`
      // и так Android — им же идут все остальные тесты этого файла.
      await pumpApp(tester, backend: _backend());
      await _openSignIn(tester);

      expect(find.widgetWithText(OutlinedButton, _button), findsOneWidget);
      // Вход по номеру при этом остаётся основным: он выше и не заменён.
      expect(find.widgetWithText(FilledButton, 'Кодты жіберу'), findsOneWidget);
    });
  });

  group('вход через Telegram', () {
    testWidgets('токен уходит на бэкенд, и экран закрывается', (tester) async {
      final backend = _backend();
      final telegram = _FakeTelegramAuth();
      await pumpApp(
        tester,
        backend: backend,
        overrides: [telegramAuthProvider.overrideWithValue(telegram)],
      );
      await _openSignIn(tester);

      await tester.tap(find.widgetWithText(OutlinedButton, _button));
      await tester.pumpAndSettle();

      // Client ID клиент берёт у сервера, а не из своей сборки.
      expect(telegram.askedClientId, _clientId);
      // Поле тела — `id_token`, как его зовут Telegram и OIDC.
      expect(_lastBody(backend, _telegramPath)['id_token'], 'tg.id.token');
      // Экран входа закрылся сам — человек вернулся туда, откуда пришёл, а
      // не на стартовый экран.
      expect(_location(tester), '/fantasy');
      expect(find.text('Аккаунт қажет'), findsNothing);
    });

    testWidgets('пара токенов сохранена — вход переживёт перезапуск',
        (tester) async {
      // Тот же хвост, что и у входа по SMS: пара уезжает в защищённое
      // хранилище, а не живёт в памяти экрана.
      final backend = _backend();
      final store = await pumpApp(
        tester,
        backend: backend,
        overrides: [
          telegramAuthProvider.overrideWithValue(_FakeTelegramAuth()),
        ],
      );
      await _openSignIn(tester);
      await tester.tap(find.widgetWithText(OutlinedButton, _button));
      await tester.pumpAndSettle();

      await restartApp(tester, store, backend: backend);

      await tester.tap(find.text('Фэнтези').last);
      await tester.pumpAndSettle();
      expect(find.text('Аккаунт қажет'), findsNothing);
    });

    testWidgets('человек закрыл окно Telegram — молча, без ошибки',
        (tester) async {
      // Отмена — не отказ: он сам её и сделал, и показывать ему нечего.
      final backend = _backend();
      await pumpApp(
        tester,
        backend: backend,
        overrides: [
          telegramAuthProvider
              .overrideWithValue(_FakeTelegramAuth(cancel: true)),
        ],
      );
      await _openSignIn(tester);

      await tester.tap(find.widgetWithText(OutlinedButton, _button));
      await tester.pumpAndSettle();

      expect(backend.requestsTo(_telegramPath), 0);
      expect(find.textContaining('сәтсіз'), findsNothing);
      // Экран остался открытым, и кнопка снова нажимается.
      expect(_location(tester), '/sign-in');
      expect(
        tester
            .widget<OutlinedButton>(
              find.widgetWithText(OutlinedButton, _button),
            )
            .onPressed,
        isNotNull,
      );
    });

    testWidgets('сорвался SDK — своя подпись, а не общая ошибка сети',
        (tester) async {
      final backend = _backend();
      await pumpApp(
        tester,
        backend: backend,
        overrides: [
          telegramAuthProvider.overrideWithValue(
            _FakeTelegramAuth(
              failure: const TelegramSignInFailed('networkError: нет сети'),
            ),
          ),
        ],
      );
      await _openSignIn(tester);

      await tester.tap(find.widgetWithText(OutlinedButton, _button));
      await tester.pumpAndSettle();

      expect(
        find.text(
          'Telegram арқылы кіру сәтсіз аяқталды. Қайталап көріңіз немесе '
          'нөмір арқылы кіріңіз',
        ),
        findsOneWidget,
      );
      // До бэкенда запрос не дошёл вовсе.
      expect(backend.requestsTo(_telegramPath), 0);
    });

    testWidgets('бэкенд не принял токен — подпись по машинному коду',
        (tester) async {
      // `telegram_token_invalid` бэкенд отдаёт, когда подпись, `aud`, `iss`
      // или срок не сошлись. Пользователю показывается подпись из ARB, а не
      // русский `detail` из конверта.
      final backend = _backend()
        ..responses[_telegramPath] = _refusal('telegram_token_invalid')
        ..statuses[_telegramPath] = [400];
      await pumpApp(
        tester,
        backend: backend,
        overrides: [
          telegramAuthProvider.overrideWithValue(_FakeTelegramAuth()),
        ],
      );
      await _openSignIn(tester);

      await tester.tap(find.widgetWithText(OutlinedButton, _button));
      await tester.pumpAndSettle();

      expect(find.text('Telegram арқылы кіру сәтсіз аяқталды'), findsOneWidget);
      expect(_location(tester), '/sign-in');
    });
  });

  group('возврат из Telegram — не адрес экрана', () {
    // Схема возврата наша же, `qfl://`, и Flutter отдаёт ссылку роутеру
    // наравне со ссылкой-приглашением. Без этой проверки человек, вернувшись
    // из Telegram, увидел бы «адрес не найден» поверх экрана входа.
    test('ссылка возврата узнаётся по схеме, хосту и пути', () {
      expect(isTelegramCallback(Uri.parse('qfl://telegram-login')), isTrue);
      expect(
        isTelegramCallback(Uri.parse('qfl://telegram-login?code=AQ&state=x')),
        isTrue,
      );
    });

    test('приглашение в лигу адресом экрана остаётся', () {
      expect(
        isTelegramCallback(Uri.parse('qfl://leagues/join/ABC123')),
        isFalse,
      );
    });
  });
}
