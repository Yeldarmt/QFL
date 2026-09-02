import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/router/app_router.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/router/route_not_found_screen.dart';
import 'package:qfl/features/leagues/join_league_screen.dart';

import '../../support/app_harness.dart';

/// Текущий адрес роутера.
String currentLocation(WidgetTester tester) {
  final context = tester.element(find.byType(NavigationBar));
  return GoRouter.of(context).state.uri.toString();
}

/// Открывает [link] так, как это делает платформа на уже запущенном
/// приложении: адресом целиком, вместе со схемой.
///
/// Именно целиком — Flutter отдаёт роутеру `data.toString()` входящего
/// intent'а, а не только путь, и подстановка одного пути прошла бы мимо того,
/// что этот тест проверяет.
Future<void> _openLink(WidgetTester tester, String link) async {
  final context = tester.element(find.byType(NavigationBar));
  GoRouter.of(context).go(link);
  await tester.pumpAndSettle();
}

void main() {
  group('навигация', () {
    testWidgets('гость стартует на матчах, а не на требовании аккаунта',
        (tester) async {
      await pumpApp(tester);

      // Фэнтези — первый таб (§8), но гостю оно показало бы «Аккаунт қажет»
      // первым, что он видит в приложении, а §4.5 требует, чтобы справочная
      // часть работала без аккаунта.
      expect(currentLocation(tester), AppRoutes.matches);
    });

    testWidgets('вошедший стартует на фэнтези', (tester) async {
      await pumpApp(tester, tokens: const TokenPair(access: 'a', refresh: 'r'));

      // Для того, у кого аккаунт есть, §8 соблюдается буквально: фэнтези —
      // ядро продукта и его стартовый экран.
      expect(currentLocation(tester), AppRoutes.fantasy);
    });

    testWidgets('каждый таб даёт адресуемый роут', (tester) async {
      await pumpApp(tester);

      const expected = {
        'Фэнтези': AppRoutes.fantasy,
        'Кесте': AppRoutes.standings,
        'Лигалар': AppRoutes.leagues,
        'Профиль': AppRoutes.profile,
        'Матчтар': AppRoutes.matches,
      };

      for (final entry in expected.entries) {
        await tester.tap(find.text(entry.key).last);
        await tester.pumpAndSettle();
        expect(
          currentLocation(tester),
          entry.value,
          reason: 'таб ${entry.key} не встал на свой адрес',
        );
      }
    });

    testWidgets('возврат с вложенного экрана оставляет на своём табе',
        (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      await tester.tap(find.text('Қаріп сынағы'));
      await tester.pumpAndSettle();
      expect(currentLocation(tester), AppRoutes.glyphProbe);

      // Кнопка «назад» ищется по типу, а не через `tester.pageBack()`: тот
      // ищет её по английскому тултипу, а интерфейс здесь казахский.
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();

      expect(currentLocation(tester), AppRoutes.profile);
      expect(find.text('Тіл'), findsOneWidget);
    });

    testWidgets('таб помнит вложенный экран при возврате на него',
        (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Қаріп сынағы'));
      await tester.pumpAndSettle();

      // Уход на соседний таб и обратно не должен ронять стек профиля:
      // у каждого таба своя история.
      await tester.tap(find.text('Кесте').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      expect(currentLocation(tester), AppRoutes.glyphProbe);
    });

    testWidgets('повторный тап по табу возвращает его в корень',
        (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();
      await tester.tap(find.text('Қаріп сынағы'));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      expect(currentLocation(tester), AppRoutes.profile);
    });

    testWidgets('ссылка-приглашение доводит гостя до вступления, а не на старт',
        (tester) async {
      await pumpApp(tester);
      expect(currentLocation(tester), AppRoutes.matches);

      await _openLink(tester, 'qfl://leagues/join/ABCD2345');

      // Критерий этапа: без аккаунта человек попадает на вступление и проходит
      // вход оттуда, а не оказывается на стартовом экране, потеряв ссылку.
      expect(currentLocation(tester), '/leagues/join/ABCD2345');
      expect(find.text('Аккаунт қажет'), findsOneWidget);
    });

    testWidgets('повторная ссылка не копит экраны', (tester) async {
      await pumpApp(tester);

      await _openLink(tester, 'qfl://leagues/join/ABCD2345');
      await _openLink(tester, 'qfl://leagues/join/ABCD2345');

      // Так ссылка приходит в уже открытое приложение (`onNewIntent` →
      // `pushRouteInformation`). Экран обязан замениться, а не встать вторым:
      // иначе «назад» уводило бы на его же копию.
      expect(currentLocation(tester), '/leagues/join/ABCD2345');
      expect(find.byType(JoinLeagueScreen), findsOneWidget);

      // Кнопка «назад» у экрана есть законно — он вложен в таб лиг, — и
      // уводить обязана в список лиг, а не на вторую копию себя.
      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();
      expect(currentLocation(tester), AppRoutes.leagues);
    });

    testWidgets('битый адрес в ссылке не роняет роутер', (tester) async {
      await pumpApp(tester);

      await _openLink(tester, 'qfl://leagues/join');
      expect(currentLocation(tester), AppRoutes.leaguesJoin);
      expect(tester.takeException(), isNull);
    });

    testWidgets('неизвестный адрес показан своим экраном, а не отладочным', (
      tester,
    ) async {
      await pumpApp(tester);

      // Схема `qfl://` объявлена без ограничения пути, поэтому приложение
      // открывает ЛЮБАЯ ссылка этой схемы — опечатка, ссылка будущей версии,
      // диплинк из пуша недели 7 с чужим адресом. По умолчанию `go_router`
      // показал бы здесь свою отладочную страницу с английским текстом
      // исключения.
      await _openLink(tester, 'qfl://nothing/here');

      expect(find.byType(RouteNotFoundScreen), findsOneWidget);
      expect(find.text('Бет табылмады'), findsOneWidget);
      expect(find.textContaining('GoException'), findsNothing);
    });

    testWidgets('с неизвестного адреса есть выход на стартовый экран', (
      tester,
    ) async {
      await pumpApp(tester);
      await _openLink(tester, 'qfl://nothing/here');

      // Возврата под этим экраном нет — на него приходят ссылкой снаружи,
      // стека под ним не существует. Поэтому выход обязателен кнопкой.
      await tester.tap(find.widgetWithText(FilledButton, 'Басты экранға'));
      await tester.pumpAndSettle();

      expect(currentLocation(tester), AppRoutes.matches);
    });

    testWidgets('ссылка без пути открывает приложение, а не ошибку', (
      tester,
    ) async {
      await pumpApp(tester);

      // Так выглядит обрезанная в мессенджере ссылка: схема есть, адреса нет.
      // Она привела в приложение, просто не сказала куда, — это не ошибка.
      await _openLink(tester, 'qfl://');

      expect(currentLocation(tester), AppRoutes.matches);
      expect(find.byType(RouteNotFoundScreen), findsNothing);
    });

    test('адрес вложенного экрана собирается из родительского', () {
      // Путь пишется относительным ('glyphs'), а адрес — константой:
      // если они разойдутся, диплинк с недели 7 приведёт в никуда.
      expect(AppRoutes.glyphProbe, '${AppRoutes.profile}/glyphs');
    });

    testWidgets('роутер переживает смену языка', (tester) async {
      await pumpApp(tester);
      await tester.tap(find.text('Профиль').last);
      await tester.pumpAndSettle();

      await tester.tap(find.text('English'));
      await tester.pumpAndSettle();

      // Роутер не пересоздаётся при смене языка — иначе открытый экран
      // сбрасывался бы на стартовый таб.
      expect(currentLocation(tester), AppRoutes.profile);
      expect(find.text('Language'), findsOneWidget);
    });
  });

  test('routerProvider отдаёт один и тот же роутер', () async {
    // Хранилище токенов подменяется, потому что роутер спрашивает сессию:
    // стартовый экран зависит от того, есть ли аккаунт. Без подмены
    // `tokenStoreProvider` бросает StateError — он переопределяется в `main`.
    FlutterSecureStorage.setMockInitialValues({});
    final tokens = await TokenStore.open();
    final container = ProviderContainer(
      overrides: [tokenStoreProvider.overrideWithValue(tokens)],
    );
    addTearDown(container.dispose);

    expect(
      identical(
        container.read(routerProvider),
        container.read(routerProvider),
      ),
      isTrue,
    );
  });
}
