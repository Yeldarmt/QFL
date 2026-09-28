import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart';

const _mePath = '/api/v1/me/';
const _saved = TokenPair(access: 'a1', refresh: 'r1');

FakeBackend _backend({Map<String, Object?>? level}) => FakeBackend({
      _mePath: me(phone: '+77012345678', displayName: null, level: level),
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
  group('уровень в профиле', () {
    testWidgets('ступень, остаток до следующей и сумма очков', (tester) async {
      await pumpApp(tester, backend: _backend(), tokens: _saved);
      await _openTab(tester, 'Профиль');

      expect(find.text('Негізгі құрам'), findsOneWidget);
      // 120 − 47: остаток считает клиент, сервер отдаёт порог следующей
      // ступени, а не разницу.
      expect(find.text('Келесі деңгейге 73 ұпай'), findsOneWidget);
      expect(find.text('47 ұпай'), findsOneWidget);
    });

    testWidgets('на верхней ступени вместо остатка — конец лестницы',
        (tester) async {
      // Следующего порога не существует, и «осталось N» сказать нечего.
      final backend = _backend(
        level: accountLevel(
          level: 5,
          name: 'Аңыз',
          pointsFrom: 450,
          nextPointsFrom: null,
          totalPoints: 512,
        ),
      );
      await pumpApp(tester, backend: backend, tokens: _saved);
      await _openTab(tester, 'Профиль');

      expect(find.text('Аңыз'), findsOneWidget);
      expect(find.text('Ең жоғары деңгей'), findsOneWidget);
      expect(find.text('512 ұпай'), findsOneWidget);
    });

    testWidgets('шкала не заполнена — строки уровня нет вовсе', (tester) async {
      // Свежая установка без `setup_fantasy_levels`: выдуманная ступень без
      // имени выглядела бы сломанным профилем.
      final backend = FakeBackend({
        _mePath: {...me(phone: '+77012345678'), 'level': null},
      });
      await pumpApp(tester, backend: backend, tokens: _saved);
      await _openTab(tester, 'Профиль');

      expect(find.text('Аккаунт'), findsOneWidget);
      expect(find.byIcon(Icons.military_tech_outlined), findsNothing);
    });

    testWidgets('четырёхзначные очки по-русски влезают в телефон',
        (tester) async {
      // Строка уровня отдаёт число в trailing, а он забирает свою ширину у
      // заголовка и подписи. По-русски число едет со словом («1280 очков»),
      // и за сезон сумма становится четырёхзначной — то есть самый широкий
      // trailing появится не на стенде, а в бою. Проверяем на узком экране,
      // а не на дефолтных 800 точках теста: перенос виден только там.
      tester.view.physicalSize = const Size(360, 800);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);

      final backend = _backend(
        level: accountLevel(
          level: 4,
          name: 'Жұлдыз',
          pointsFrom: 260,
          nextPointsFrom: 450,
          totalPoints: 1280,
        ),
      );
      await pumpApp(tester, backend: backend, tokens: _saved, language: 'ru');
      await _openTab(tester, 'Профиль');

      // Переполнения нет: виджет-тест уронил бы прогон исключением рендера.
      expect(find.text('Жұлдыз'), findsOneWidget);
      expect(find.text('1280 очков'), findsOneWidget);
    });

    testWidgets('смена языка меняет название ступени без перезапроса',
        (tester) async {
      // Дефект, найденный на прогоне этапа 5: подпись и число переключались,
      // а название ступени оставалось казахским. `meProvider` зависит только
      // от сессии и профиль не перезапрашивает, поэтому готовое `name` с
      // сервера так и оставалось бы прежним до следующего входа. Бэкенд здесь
      // отвечает ОДИН раз — если строка меняется, значит клиент выбрал её из
      // трёх полей контракта, а не сходил в сеть.
      final backend = FakeBackend({
        _mePath: me(
          phone: '+77012345678',
          level: accountLevel(
            level: 1,
            name: 'Қосалқы құрам',
            nameRu: 'Резерв',
            nameEn: 'Reserve',
            pointsFrom: 0,
            nextPointsFrom: 40,
            totalPoints: 10,
          ),
        ),
      });
      await pumpApp(tester, backend: backend, tokens: _saved, language: 'kk');
      await _openTab(tester, 'Профиль');
      expect(find.text('Қосалқы құрам'), findsOneWidget);

      await tester.tap(find.text('Русский'));
      await tester.pumpAndSettle();

      expect(find.text('Резерв'), findsOneWidget);
      expect(find.text('Қосалқы құрам'), findsNothing);
      expect(backend.requests.where((r) => r.path == _mePath).length, 1);
    });

    testWidgets('гостю уровня нет — он живёт в блоке аккаунта',
        (tester) async {
      await pumpApp(tester, backend: _backend());
      await _openTab(tester, 'Профиль');

      expect(find.text('Негізгі құрам'), findsNothing);
    });
  });
}
