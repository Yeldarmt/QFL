import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';

const _requestCodePath = '/api/v1/auth/phone/request-code/';
const _verifyPath = '/api/v1/auth/phone/verify/';
const _mePath = '/api/v1/me/';

/// Бэкенд, у которого запрос кода принимается, а код `123456` верен.
FakeBackend _backend() => FakeBackend({
      // 202 без тела — сервер не подтверждает, что номер существует.
      _requestCodePath: <String, Object?>{},
      _verifyPath: {'access': 'a1', 'refresh': 'r1'},
      _mePath: {
        'id': 1,
        'phone': '+77012345678',
        'email': '',
        'display_name': null,
        'favorite_team': null,
        'language': 'kk',
      },
    })
      ..statuses[_requestCodePath] = [202];

/// Конверт отказа, как его собирает `config/exceptions.py`.
Map<String, Object?> _refusal(String code) => {
      'code': code,
      'detail': 'Текст для логов, пользователю не показывается.',
      'fields': null,
    };

/// Открывает таб по подписи в нижней навигации.
Future<void> _openTab(WidgetTester tester, String label) async {
  await tester.tap(find.text(label).last);
  await tester.pumpAndSettle();
}

/// Доходит до экрана входа из таба фэнтези — тем же путём, что и пользователь.
Future<void> _openSignIn(WidgetTester tester) async {
  await _openTab(tester, 'Фэнтези');
  await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
  await tester.pumpAndSettle();
}

/// Проходит первый шаг: вводит номер и запрашивает код.
Future<void> _enterPhone(
  WidgetTester tester, {
  String phone = '8 701 234 56 78',
}) async {
  await tester.enterText(find.byType(TextField), phone);
  await tester.pump();
  await tester.tap(find.widgetWithText(FilledButton, 'Кодты жіберу'));
  await tester.pumpAndSettle();
}

/// Тело последнего запроса на путь.
Map<String, Object?> _lastBody(FakeBackend backend, String path) {
  final request =
      backend.requests.lastWhere((request) => request.path == path);
  final data = request.data;
  return (data is String ? jsonDecode(data) : data) as Map<String, Object?>;
}

String _location(WidgetTester tester) {
  final context = tester.element(find.byType(Scaffold).first);
  return GoRouter.of(context).state.uri.toString();
}

void main() {
  group('вход по телефону', () {
    // Канон знает бэкенд (`apps/accounts/phone.py`): он понимает и `87…`, и
    // `+7…`, и пробелы, и сводит их к одному `+7XXXXXXXXXX`. Клиент, который
    // «поможет» и приведёт номер сам, отказал бы абоненту нового операторского
    // кода раньше, чем до него дойдёт нормализация.
    //
    // По тесту на форму, а не один тест с циклом: второй `pumpApp` в том же
    // тесте переиспользовал бы элемент `ProviderScope` вместе с состоянием
    // (та же причина, по которой `restartApp` сносит дерево пустым виджетом).
    for (final form in ['+77012345678', '87012345678', '8 701 234 56 78']) {
      testWidgets('номер «$form» уходит на бэкенд как введён', (tester) async {
        final backend = _backend();
        await pumpApp(tester, backend: backend);
        await _openSignIn(tester);

        await _enterPhone(tester, phone: form);

        expect(_lastBody(backend, _requestCodePath)['phone'], form);
        // И экран перешёл ко вводу кода, а не остался на номере с ошибкой.
        expect(find.text('Кодты енгізіңіз'), findsOneWidget);
      });
    }

    testWidgets('на шаге кода виден номер, на который он ушёл',
        (tester) async {
      await pumpApp(tester, backend: _backend());
      await _openSignIn(tester);

      await _enterPhone(tester);

      // Показывается введённое пользователем: канонический вид сервер
      // намеренно не возвращает (202 без тела).
      expect(
        find.text('Код 8 701 234 56 78 нөміріне жіберілді'),
        findsOneWidget,
      );
    });

    testWidgets('кнопки Apple на экране входа нет вовсе', (tester) async {
      // `QFL_APPLE_CLIENT_IDS` пуст, и системная проверка `accounts.W001`
      // прямо запрещает показывать вход через Apple до получения
      // идентификатора Apple Developer.
      await pumpApp(tester, backend: _backend());
      await _openSignIn(tester);

      expect(find.textContaining('Apple'), findsNothing);
    });

    testWidgets('«изменить номер» возвращает к первому шагу с тем же номером',
        (tester) async {
      await pumpApp(tester, backend: _backend());
      await _openSignIn(tester);
      await _enterPhone(tester);

      await tester.tap(find.widgetWithText(TextButton, 'Нөмірді өзгерту'));
      await tester.pumpAndSettle();

      // Экран входа при этом не закрылся — своя кнопка, а не системное
      // «назад», которое вернуло бы пользователя в таб.
      expect(_location(tester), '/sign-in');
      // И номер набирать заново не нужно.
      expect(find.text('8 701 234 56 78'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Кодты жіберу'), findsOneWidget);
    });

    testWidgets('повторное нажатие не уходит вторым SMS', (tester) async {
      // Каждое сообщение — прямые деньги (§6.3), и ставка на номер всего три
      // кода в час.
      final backend = _backend()..delay = const Duration(seconds: 1);
      await pumpApp(tester, backend: backend);
      await _openSignIn(tester);

      await tester.enterText(find.byType(TextField), '+77012345678');
      await tester.pump();
      final button = find.widgetWithText(FilledButton, 'Кодты жіберу');
      await tester.tap(button);
      await tester.pump();

      // Пока запрос в полёте, кнопка не нажимается.
      expect(tester.widget<FilledButton>(button).onPressed, isNull);

      // Медленный ответ надо переждать явно: `pumpAndSettle` кадров не ждёт,
      // пока их никто не планирует, и вышел бы из теста с живым таймером.
      await tester.pump(const Duration(seconds: 1));
      await tester.pumpAndSettle();
      expect(backend.requestsTo(_requestCodePath), 1);
    });
  });

  group('отказы бэкенда — своей подписью, а не общей ошибкой', () {
    testWidgets('квота номера: четвёртый код за час', (tester) async {
      // `QFL_SMS_PER_PHONE_HOUR` — три кода на один номер в час.
      final backend = _backend()
        ..responses[_requestCodePath] = _refusal('sms_quota_exceeded')
        ..statuses[_requestCodePath] = [400];
      await pumpApp(tester, backend: backend);
      await _openSignIn(tester);

      await _enterPhone(tester);

      expect(
        find.text('Кодты тым жиі сұрадыңыз. Сәлден соң қайталаңыз'),
        findsOneWidget,
      );
      // Шаг не сменился: кода не будет, и ждать его негде.
      expect(find.text('Кодты енгізіңіз'), findsNothing);
    });

    testWidgets('ставка на адрес: 429 отличается от квоты номера',
        (tester) async {
      // Ставка `sms_code` считает адрес, а не телефон, и её можно исчерпать
      // чужими запросами из общего Wi-Fi — поэтому подпись другая.
      final backend = _backend()
        ..responses[_requestCodePath] = _refusal('throttled')
        ..statuses[_requestCodePath] = [429];
      await pumpApp(tester, backend: backend);
      await _openSignIn(tester);

      await _enterPhone(tester);

      expect(
        find.text('Тым көп сұрау жіберілді. Сәлден соң қайталаңыз'),
        findsOneWidget,
      );
      expect(
        find.text('Кодты тым жиі сұрадыңыз. Сәлден соң қайталаңыз'),
        findsNothing,
      );
    });

    testWidgets('неразобранный номер: подпись есть, шаг тот же',
        (tester) async {
      final backend = _backend()
        ..responses[_requestCodePath] = _refusal('phone_invalid')
        ..statuses[_requestCodePath] = [400];
      await pumpApp(tester, backend: backend);
      await _openSignIn(tester);

      await _enterPhone(tester, phone: '+79001234567');

      expect(find.text('Телефон нөмірін тексеріңіз'), findsOneWidget);
    });

    testWidgets('неверный код: подпись, и поле не очищается молча',
        (tester) async {
      final backend = _backend()
        ..responses[_verifyPath] = _refusal('code_invalid')
        ..statuses[_verifyPath] = [400];
      await pumpApp(tester, backend: backend);
      await _openSignIn(tester);
      await _enterPhone(tester);

      await tester.enterText(find.byType(TextField), '111111');
      await tester.pump();
      await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
      await tester.pumpAndSettle();

      expect(find.text('Код сәйкес келмеді'), findsOneWidget);
      // Человек правит одну цифру, а не набирает шесть заново.
      expect(find.text('111111'), findsOneWidget);
    });

    testWidgets('просроченный код: подпись, отличная от неверного',
        (tester) async {
      // На бэкенде это один код `code_expired` на три причины (истёк, не
      // запрашивался, попытки исчерпаны) — пользователю от всех трёх нужно
      // одно: запросить код заново.
      final backend = _backend()
        ..responses[_verifyPath] = _refusal('code_expired')
        ..statuses[_verifyPath] = [400];
      await pumpApp(tester, backend: backend);
      await _openSignIn(tester);
      await _enterPhone(tester);

      await tester.enterText(find.byType(TextField), '123456');
      await tester.pump();
      await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
      await tester.pumpAndSettle();

      expect(find.text('Кодтың мерзімі өтті. Жаңасын сұраңыз'), findsOneWidget);
      expect(find.text('Код сәйкес келмеді'), findsNothing);
    });

    testWidgets('обрыв связи — не отказ по правилу', (tester) async {
      // Здесь помочь может сам пользователь, поэтому подпись про соединение,
      // а не «не удалось войти».
      final backend = _backend();
      await pumpApp(tester, backend: backend);
      await _openSignIn(tester);

      backend.offline = true;
      await _enterPhone(tester);

      expect(find.text('Байланыс жоқ'), findsOneWidget);
    });
  });

  group('повторная отправка кода', () {
    testWidgets('сразу после отправки кнопка занята обратным отсчётом',
        (tester) async {
      final now = DateTime(2026, 9, 1, 12);
      await pumpApp(tester, backend: _backend(), now: () => now);
      await _openSignIn(tester);
      await _enterPhone(tester);

      // Пауза — минута: столько примерно идёт SMS, а три кода в час
      // кончаются за минуту нажатий.
      final resend = find.widgetWithText(TextButton, 'Қайта жіберу — 60 с');
      expect(resend, findsOneWidget);
      expect(tester.widget<TextButton>(resend).onPressed, isNull);
    });

    testWidgets('по истечении паузы кнопка оживает и высылает код заново',
        (tester) async {
      var now = DateTime(2026, 9, 1, 12);
      final backend = _backend();
      await pumpApp(tester, backend: backend, now: () => now);
      await _openSignIn(tester);
      await _enterPhone(tester);

      now = now.add(const Duration(seconds: 61));
      // Тикает раз в секунду — этого кадра хватает, чтобы подпись обновилась.
      await tester.pump(const Duration(seconds: 1));

      await tester.tap(find.widgetWithText(TextButton, 'Кодты қайта жіберу'));
      await tester.pumpAndSettle();

      expect(backend.requestsTo(_requestCodePath), 2);
    });

    testWidgets('квота номера на шаге кода тоже ставит паузу',
        (tester) async {
      // Квоту сервер отдаёт без `Retry-After` — окно она считает своё (час и
      // сутки) и точного времени назвать не может. Своя пауза здесь не
      // обещание успеха, а защита от очереди бесполезных запросов.
      var now = DateTime(2026, 9, 1, 12);
      final backend = _backend()
        ..sequences[_requestCodePath] = [
          <String, Object?>{},
          _refusal('sms_quota_exceeded'),
        ]
        ..statuses[_requestCodePath] = [202, 400];
      await pumpApp(tester, backend: backend, now: () => now);
      await _openSignIn(tester);
      await _enterPhone(tester);

      now = now.add(const Duration(seconds: 61));
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.widgetWithText(TextButton, 'Кодты қайта жіберу'));
      await tester.pumpAndSettle();

      expect(
        find.text('Кодты тым жиі сұрадыңыз. Сәлден соң қайталаңыз'),
        findsOneWidget,
      );
      expect(
        find.widgetWithText(TextButton, 'Қайта жіберу — 60 с'),
        findsOneWidget,
      );
    });

    testWidgets('после 429 пауза берётся из Retry-After, а не своя',
        (tester) async {
      // Своя минута после отказа по ставке привела бы ко второму такому же
      // отказу: окно у ставки — час.
      var now = DateTime(2026, 9, 1, 12);
      final backend = _backend()
        ..sequences[_requestCodePath] = [
          <String, Object?>{},
          _refusal('throttled'),
        ]
        ..statuses[_requestCodePath] = [202, 429]
        ..headers[_requestCodePath] = {
          'Retry-After': ['300'],
        };
      await pumpApp(tester, backend: backend, now: () => now);
      await _openSignIn(tester);
      await _enterPhone(tester);

      now = now.add(const Duration(seconds: 61));
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.widgetWithText(TextButton, 'Кодты қайта жіберу'));
      await tester.pumpAndSettle();

      expect(
        find.widgetWithText(TextButton, 'Қайта жіберу — 300 с'),
        findsOneWidget,
      );
    });
  });

  group('вход состоялся', () {
    testWidgets('пользователь возвращается туда, откуда его отправили',
        (tester) async {
      // Не на стартовый экран: вход открывается `push` поверх таба, и после
      // него человек продолжает с того места, где его остановили.
      await pumpApp(tester, backend: _backend());
      await _openSignIn(tester);
      await _enterPhone(tester);

      await tester.enterText(find.byType(TextField), '123456');
      await tester.pump();
      await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
      await tester.pumpAndSettle();

      expect(_location(tester), '/fantasy');
      // И раздел открылся: требования аккаунта больше нет.
      expect(find.text('Аккаунт қажет'), findsNothing);
    });

    testWidgets('пара токенов сохранена — вход переживёт перезапуск',
        (tester) async {
      final backend = _backend();
      final store = await pumpApp(tester, backend: backend);
      await _openSignIn(tester);
      await _enterPhone(tester);
      await tester.enterText(find.byType(TextField), '123456');
      await tester.pump();
      await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
      await tester.pumpAndSettle();

      await restartApp(tester, store, backend: backend);

      await _openTab(tester, 'Фэнтези');
      expect(find.text('Аккаунт қажет'), findsNothing);
    });
  });
}
