import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/theme/app_spacing.dart';

import '../../support/app_harness.dart';
import '../../support/fake_backend.dart';
import '../../support/fixtures.dart' as fixtures;

/// Блокировка устаревшей версии (§7): экран, который нельзя закрыть.
///
/// Проверяется и обратное — что приложение НЕ заперто, пока конфиг не доехал
/// или версия достаточна: ошибочная блокировка стоит дороже пропущенного
/// обновления, потому что бьёт по всем разом и снимается только релизом.
const _configPath = '/api/v1/config/';

FakeBackend _backend({
  String minAppVersion = '1.0.0',
  String storeUrlAndroid = '',
}) =>
    FakeBackend({
      _configPath: fixtures.config(
        minAppVersion: minAppVersion,
        storeUrlAndroid: storeUrlAndroid,
      ),
    });

void main() {
  testWidgets('версия старее минимальной запирает приложение', (tester) async {
    await pumpApp(tester, backend: _backend(minAppVersion: '9.0.0'));

    expect(find.text('Қосымшаны жаңарту қажет'), findsOneWidget);
    // Не «поверх экрана», а вместо него: нижней навигации под блокировкой нет
    // вовсе, то есть уйти с неё некуда.
    expect(find.text('Матчтар'), findsNothing);
  });

  testWidgets('версия, равная минимальной, блокировки не даёт', (tester) async {
    await pumpApp(tester, backend: _backend());

    expect(find.text('Қосымшаны жаңарту қажет'), findsNothing);
    expect(find.text('Матчтар'), findsWidgets);
  });

  testWidgets('конфиг не доехал — приложение работает как обычно', (
    tester,
  ) async {
    // Сети нет вовсе: `configProvider` устроен cache-first, а старт ждёт его
    // не дольше двух секунд (`StartupGate`), поэтому «версия неизвестна» —
    // штатное состояние первого запуска, а не повод запереть человека (§3.4).
    await pumpApp(tester, backend: FakeBackend(const {})..offline = true);

    expect(find.text('Қосымшаны жаңарту қажет'), findsNothing);
    expect(find.text('Матчтар'), findsWidgets);
  });

  testWidgets('без адреса стора экран показывается без кнопки', (tester) async {
    await pumpApp(tester, backend: _backend(minAppVersion: '9.0.0'));

    expect(find.text('Қосымшаны жаңарту қажет'), findsOneWidget);
    // Приложение не опубликовано (§10): кнопка уводила бы на пустую страницу
    // стора — обещание, которого никто не выполнит.
    expect(find.text('Жаңарту'), findsNothing);
  });

  testWidgets('кнопка обновления идёт во всю ширину, как всякое действие', (
    tester,
  ) async {
    // `ds-parity` этапа 9: `ExternalLinkButton` несла в себе раскладку своего
    // первого экрана (факты матча) и на экране блокировки прижималась влево —
    // единственное действие экрана, который нельзя закрыть, оказывалось
    // слабее любой другой кнопки приложения. Раскладка переехала к месту, и
    // геометрия закреплена здесь, чтобы правка не откатилась молча.
    await pumpApp(
      tester,
      backend: _backend(
        minAppVersion: '9.0.0',
        storeUrlAndroid: 'https://play.google.com/store/apps/details?id=kz.qfl',
      ),
    );

    final button = tester.getRect(find.byType(OutlinedButton));
    final screen = tester.getRect(find.byType(MaterialApp));

    // Кнопка занимает ширину содержимого `StatusView`, а не жмётся к краю:
    // допуск — внутренние отступы экрана состояния с обеих сторон.
    expect(button.width, greaterThan(screen.width - 4 * AppSpacing.xxl));
    expect(
      button.center.dx,
      moreOrLessEquals(screen.center.dx, epsilon: 1),
    );
  });

  testWidgets('на iOS кнопка ведёт в App Store, а не в Google Play', (
    tester,
  ) async {
    // Ветка платформы выбирается `defaultTargetPlatform`, и ошибка в ней
    // означала бы, что на одной из двух платформ кнопки нет вовсе.
    debugDefaultTargetPlatformOverride = TargetPlatform.iOS;
    try {
      await pumpApp(
        tester,
        backend: FakeBackend({
          _configPath: fixtures.config(
            minAppVersion: '9.0.0',
            storeUrlIos: 'https://apps.apple.com/app/id0000000000',
          ),
        }),
      );

      expect(find.text('Жаңарту'), findsOneWidget);
    } finally {
      // Сброс до конца тела теста, а не в `addTearDown`: фреймворк сверяет
      // отладочные переменные раньше, чем доходит до уборки.
      debugDefaultTargetPlatformOverride = null;
    }
  });

  testWidgets('пришёл адрес стора — появилась кнопка обновления', (
    tester,
  ) async {
    // Кнопка приезжает настройкой деплоя, а не релизом клиента.
    await pumpApp(
      tester,
      backend: _backend(
        minAppVersion: '9.0.0',
        storeUrlAndroid: 'https://play.google.com/store/apps/details?id=kz.qfl',
      ),
    );

    expect(find.text('Жаңарту'), findsOneWidget);
  });
}
