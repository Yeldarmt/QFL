import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';

const _mePath = '/api/v1/me/';
const _saved = TokenPair(access: 'a1', refresh: 'r1');

FakeBackend _backend() => FakeBackend({
      _mePath: {
        'id': 1,
        'phone': '+77012345678',
        'email': '',
        'display_name': null,
        'favorite_team': null,
        'language': 'kk',
      },
    });

Future<void> _openTab(WidgetTester tester, String label) async {
  await tester.tap(find.text(label).last);
  await tester.pumpAndSettle();
}

void main() {
  group('аккаунт в профиле', () {
    testWidgets('телефон входа показан вошедшему', (tester) async {
      await pumpApp(tester, backend: _backend(), tokens: _saved);
      await _openTab(tester, 'Профиль');

      expect(find.text('Аккаунт'), findsOneWidget);
      expect(find.text('+77012345678'), findsOneWidget);
      expect(find.text('Аккаунттан шығу'), findsOneWidget);
    });

    testWidgets('гостю блока аккаунта нет, и второй кнопки входа тоже',
        (tester) async {
      // Вход в систему один — его открывают табы фэнтези и лиг, которые
      // аккаунт и требуют (§4.5). Кнопка здесь была бы вторым входом из
      // места, где аккаунт ни для чего не нужен.
      await pumpApp(tester, backend: _backend());
      await _openTab(tester, 'Профиль');

      expect(find.text('Аккаунт'), findsNothing);
      expect(find.text('Аккаунттан шығу'), findsNothing);
      expect(find.text('Кіру'), findsNothing);
      // А язык на месте: профиль работает без аккаунта как работал.
      expect(find.text('Тіл'), findsOneWidget);
    });

    testWidgets('без сети выход на месте, а номера просто нет',
        (tester) async {
      // Выход целиком локальный — чёрного списка токенов на бэкенде нет, — и
      // отсутствие сети не должно запирать пользователя в аккаунте.
      final backend = _backend()..offline = true;
      await pumpApp(tester, backend: backend, tokens: _saved);
      await _openTab(tester, 'Профиль');

      expect(find.text('Аккаунттан шығу'), findsOneWidget);
      expect(find.text('+77012345678'), findsNothing);
      // Ни спиннера, ни ошибки: профиль обязан выглядеть законченным.
      expect(find.byType(CircularProgressIndicator), findsNothing);
    });

    testWidgets('выход без подтверждения снова закрывает фэнтези и лиги',
        (tester) async {
      await pumpApp(tester, backend: _backend(), tokens: _saved);
      await _openTab(tester, 'Профиль');

      await tester.tap(find.text('Аккаунттан шығу'));
      await tester.pumpAndSettle();

      // Решение kickoff этапа 3: диалога нет — одно нажатие и выход.
      expect(find.byType(AlertDialog), findsNothing);
      expect(find.text('Аккаунттан шығу'), findsNothing);

      for (final tab in ['Фэнтези', 'Лигалар']) {
        await _openTab(tester, tab);
        expect(
          find.text('Аккаунт қажет'),
          findsOneWidget,
          reason: 'таб $tab остался открытым после выхода',
        );
      }
    });
  });
}
