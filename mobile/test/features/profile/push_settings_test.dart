import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/settings/push_preferences.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fake_push.dart';
import '../../support/fixtures.dart';

const _devicesPath = '/api/v1/devices/';
const _mePath = '/api/v1/me/';
const _teamsPath = '/api/v1/teams/';
const _leaguesPath = '/api/v1/fantasy/leagues/';
const _requestCodePath = '/api/v1/auth/phone/request-code/';
const _verifyPath = '/api/v1/auth/phone/verify/';
const _tokens = TokenPair(access: 'a1', refresh: 'r1');

Map<String, Object?> _me({int? favoriteTeam}) => {
  'id': 1,
  'phone': '+77012345678',
  'email': '',
  'display_name': 'Ерасыл',
  'favorite_team': favoriteTeam,
  'language': 'kk',
};

Map<String, Object?> _device({Map<String, bool> settings = const {}}) => {
  'id': 1,
  'push_token': 'fcm-token-1',
  'platform': 'android',
  'is_active': true,
  'is_linked_to_account': false,
  'app_version': '1.0.0',
  'language': 'kk',
  'timezone': 'Asia/Almaty',
  'quiet_hours_start': null,
  'quiet_hours_end': null,
  'push_settings': settings,
  'favorite_team': null,
};

/// Ответ регистрации собирается из запроса — так же, как это делает бэкенд:
/// присланные тумблеры сливаются с сохранёнными, а наружу уходит полный набор
/// из шести ключей (`DeviceSerializer.to_representation`). Статичный ответ
/// откатывал бы правку, которую тест только что сделал.
Object? _registeredDevice(RequestOptions request) {
  final body = jsonDecode(jsonEncode(request.data)) as Map<String, Object?>;
  final sent = (body['push_settings'] as Map?)?.cast<String, bool>() ?? {};
  return {
    ..._device(),
    'push_settings': {
      for (final category in PushCategoryKey.values)
        category.key: sent[category.key] ?? true,
    },
    'quiet_hours_start': body['quiet_hours_start'],
    'quiet_hours_end': body['quiet_hours_end'],
    'favorite_team': body['favorite_team'],
  };
}

FakeBackend _backend() => FakeBackend({
  _devicesPath: _device(),
  _mePath: _me(),
  _teamsPath: [fullTeam(7, 'Қайрат'), fullTeam(8, 'Астана')],
  _leaguesPath: <Object?>[],
  _requestCodePath: <String, Object?>{},
  _verifyPath: {'access': 'a1', 'refresh': 'r1'},
})
  ..statuses[_requestCodePath] = [202]
  ..handlers[_devicesPath] = _registeredDevice;

/// Открывает настройки пушей тем же путём, что и человек: профиль → строка.
Future<void> _openPushSettings(
  WidgetTester tester, {
  FakeBackend? backend,
  TokenPair? tokens,
  PushPreferences? preferences,
  bool permitted = true,
}) async {
  tester.view.physicalSize = const Size(900, 3600);
  tester.view.devicePixelRatio = 1;
  addTearDown(tester.view.reset);

  await pumpApp(
    tester,
    backend: backend,
    tokens: tokens,
    pushPreferences: preferences,
    push: FakePushMessaging(permitted: permitted),
    environment: FakeDeviceEnvironment(),
  );
  await tester.tap(find.text('Профиль').last);
  await tester.pumpAndSettle();
  await tester.tap(find.text('Push-хабарламалар').last);
  await tester.pumpAndSettle();
}

Map<String, Object?> _lastBody(FakeBackend backend, String path) {
  final request = backend.requests.lastWhere((r) => r.path == path);
  return jsonDecode(jsonEncode(request.data)) as Map<String, Object?>;
}

SwitchListTile _switch(WidgetTester tester, String label) =>
    tester.widget<SwitchListTile>(
      find.widgetWithText(SwitchListTile, label),
    );

void main() {
  testWidgets('выключенный тумблер дедлайна гасит оба ключа контракта', (
    tester,
  ) async {
    // §2.4 называет дедлайн одним пунктом, а ключей в контракте два: делить
    // их в интерфейсе значило бы обещать комбинацию, которой человек не
    // задумывал (решение 1 kickoff этапа 7).
    final backend = _backend();
    await _openPushSettings(tester, backend: backend, tokens: _tokens);

    await tester.tap(find.widgetWithText(SwitchListTile, 'Тур дедлайны'));
    await tester.pumpAndSettle();

    final body = _lastBody(backend, _devicesPath);
    final settings = body['push_settings']! as Map<String, Object?>;
    expect(settings['deadline_24h'], isFalse);
    expect(settings['deadline_1h'], isFalse);
    // Соседние категории один тумблер не трогает.
    expect(settings['lineups'], isTrue);
    expect(_switch(tester, 'Тур дедлайны').value, isFalse);
  });

  testWidgets('тихие часы уезжают парой границ и снимаются парой', (
    tester,
  ) async {
    final backend = _backend();
    await _openPushSettings(tester, backend: backend, tokens: _tokens);

    await tester.tap(find.widgetWithText(SwitchListTile, 'Түнде мазаламау'));
    await tester.pumpAndSettle();

    final enabled = _lastBody(backend, _devicesPath);
    expect(enabled['quiet_hours_start'], '22:00');
    expect(enabled['quiet_hours_end'], '08:00');
    // Таймзона уезжает тем же телом: тихие часы бэкенд считает по ней (§6.4).
    expect(enabled['timezone'], 'Asia/Almaty');

    await tester.tap(find.widgetWithText(SwitchListTile, 'Түнде мазаламау'));
    await tester.pumpAndSettle();

    final disabled = _lastBody(backend, _devicesPath);
    expect(disabled['quiet_hours_start'], isNull);
    expect(disabled['quiet_hours_end'], isNull);
  });

  testWidgets('гостю категории фэнтези видны, но не переключаются', (
    tester,
  ) async {
    // §4.5: справочная часть работает без аккаунта, а дедлайн и очки
    // адресуются человеку — гостю их адресовать не на что. Прятать их вовсе
    // значило бы обещать, что пушей всего три.
    await _openPushSettings(tester, backend: _backend());

    expect(_switch(tester, 'Тур дедлайны').onChanged, isNull);
    expect(_switch(tester, 'Ойыншыларымның ұпайлары').onChanged, isNull);
    expect(find.text('Аккаунт қажет'), findsNWidgets(2));
    // Справочные категории у гостя работают.
    expect(_switch(tester, 'Сүйікті клубтың голы').onChanged, isNotNull);
    expect(_switch(tester, 'Жарияланған құрамдар').onChanged, isNotNull);
  });

  testWidgets('гость выбирает любимый клуб, и он уезжает в устройство', (
    tester,
  ) async {
    // Без этого тумблер «гол любимого клуба» у гостя не включает ничего:
    // клуб живёт в профиле, которого у него нет (решение 5 kickoff этапа 6).
    final backend = _backend();
    await _openPushSettings(tester, backend: backend);

    await tester.tap(find.text('Таңдалмаған'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қайрат').last);
    await tester.pumpAndSettle();

    expect(_lastBody(backend, _devicesPath)['favorite_team'], 7);
    expect(find.text('Қайрат'), findsOneWidget);
  });

  testWidgets('клуб, выбранный до входа, переезжает в профиль', (
    tester,
  ) async {
    // Бэкенд читает `Device.favorite_team` только при `user IS NULL`: без
    // переноса вход молча выключал бы голы клуба (решение 4 kickoff этапа 7).
    final backend = _backend();
    await _openPushSettings(tester, backend: backend);
    await tester.tap(find.text('Таңдалмаған'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Қайрат').last);
    await tester.pumpAndSettle();

    await tester.tap(find.text('Фэнтези').last);
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '+77012345678');
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, 'Кодты жіберу'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), '123456');
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, 'Кіру'));
    await tester.pumpAndSettle();

    // Перенос идёт вторым запросом ПОСЛЕ входа и экран его не ждёт, поэтому
    // проверяется он по факту ушедшего PATCH, а не по кадру.
    expect(_lastBody(backend, _mePath)['favorite_team'], 7);
  });

  testWidgets('отказ сети сообщает, что изменение не сохранено', (
    tester,
  ) async {
    final backend = _backend();
    await _openPushSettings(tester, backend: backend, tokens: _tokens);
    backend.failing.add(_devicesPath);

    await tester.tap(
      find.widgetWithText(SwitchListTile, 'Жарияланған құрамдар'),
    );
    await tester.pumpAndSettle();

    expect(find.text('Сақталмады. Қайталап көріңіз'), findsOneWidget);
    // Локально правка осталась: в самолёте она обязана дожить до сети.
    expect(_switch(tester, 'Жарияланған құрамдар').value, isFalse);
  });

  testWidgets('без разрешения экран объясняет молчание и остаётся рабочим', (
    tester,
  ) async {
    // Отказавшему в разрешении устройство не регистрируется вовсе (решение 7
    // kickoff этапа 6) — пустые тумблеры были бы враньём: настройки у него
    // есть, они просто никуда не уезжают.
    final backend = _backend();
    await _openPushSettings(tester, backend: backend, permitted: false);

    expect(find.text('Хабарламалар өшірулі'), findsOneWidget);
    // Заголовок секции и имя переключателя различаются: два «Тыныш сағаттар»
    // подряд читались бы как сбой вёрстки.
    expect(find.text('Тыныш сағаттар'), findsOneWidget);
    expect(_switch(tester, 'Жарияланған құрамдар').onChanged, isNotNull);

    await tester.tap(
      find.widgetWithText(SwitchListTile, 'Жарияланған құрамдар'),
    );
    await tester.pumpAndSettle();

    // Ни запроса, ни жалобы: наверху уже висит строка состояния, и второе
    // сообщение о том же было бы шумом на каждый тап.
    expect(backend.requestsTo(_devicesPath), 0);
    expect(find.text('Сақталмады. Қайталап көріңіз'), findsNothing);
    expect(_switch(tester, 'Жарияланған құрамдар').value, isFalse);
  });

  testWidgets('экран открывается на последнем известном состоянии', (
    tester,
  ) async {
    // Спиннер во весь экран ради локального чтения означал бы пустой экран
    // при каждом открытии в метро.
    await _openPushSettings(
      tester,
      preferences: const PushPreferences().withCategories({
        PushCategoryKey.matchStartEnd: false,
      }),
    );

    expect(
      _switch(tester, 'Матчтың басталуы мен аяқталуы').value,
      isFalse,
    );
    expect(_switch(tester, 'Жарияланған құрамдар').value, isTrue);
  });

  testWidgets('экран настроек — свой адрес, и «назад» ведёт в профиль', (
    tester,
  ) async {
    // Подэкран открывается `go`, а не `push`: `push` рисует его поверх, не
    // трогая адрес, — на web это видно в адресной строке (находка
    // `devtools-verify` этапа 7), а на устройстве означает, что у экрана нет
    // собственного адреса вовсе. Возврат от этого не страдает: маршрут вложен
    // в `/profile`, и роутер строит оба экрана стопкой.
    await _openPushSettings(tester, backend: _backend());

    expect(_location(tester), AppRoutes.pushSettings);
    await tester.tap(find.byType(BackButton));
    await tester.pumpAndSettle();

    expect(_location(tester), AppRoutes.profile);
    expect(find.text('Push-хабарламалар'), findsOneWidget);
  });
}

String _location(WidgetTester tester) {
  final context = tester.element(find.byType(Scaffold).first);
  return GoRouter.of(context).state.uri.toString();
}
