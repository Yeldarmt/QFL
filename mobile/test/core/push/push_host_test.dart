import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/push/notification_channels.dart';
import 'package:qfl/core/push/push_notification.dart';
import 'package:qfl/core/push/push_providers.dart';
import 'package:qfl/core/router/route_not_found_screen.dart';
import 'package:qfl/features/matches/match_screen.dart';

import '../../support/app_harness.dart';
import '../../support/fake_analytics.dart';
import '../../support/fake_push.dart';

const _deadline = PushNotification(
  event: 'deadline_1h',
  category: 'fantasy_deadline',
  title: 'Тур жабылады',
  body: 'Құрамды бір сағат ішінде бекітіңіз',
  link: 'qfl://fantasy/team',
);

const _goal = PushNotification(
  event: 'favorite_team_goal',
  category: 'favorite_team_goal',
  title: 'Қайраттың голы',
  body: '1:0',
  link: 'qfl://matches/42',
);

/// Каналы Android без платформы: запоминает, какие имена ему передали.
class _RecordingChannels implements NotificationChannels {
  final List<NotificationChannelNames> synced = [];

  @override
  Future<void> sync(NotificationChannelNames names) async => synced.add(names);
}

const _tokens = TokenPair(access: 'access-1', refresh: 'refresh-1');

void main() {
  testWidgets('пуш о дедлайне из закрытого приложения открывает команду', (
    tester,
  ) async {
    // DoD недели: приложение подняли тапом по нотификации, и первый же экран,
    // который человек видит, — команда, а не стартовый. С недели 11 корень
    // таба — дом, поэтому пуш «закрепите состав» ведёт на `fantasy/team`.
    await pumpApp(
      tester,
      tokens: _tokens,
      push: FakePushMessaging(launch: _deadline),
    );

    expect(find.widgetWithText(AppBar, 'Менің командам'), findsOneWidget);
  });

  testWidgets('тап по пушу в фоне открывает экран из payload', (tester) async {
    final messaging = FakePushMessaging();
    final analytics = FakeAnalytics();
    await pumpApp(
      tester,
      tokens: _tokens,
      push: messaging,
      analytics: analytics,
    );

    messaging.tap(_goal);
    await tester.pumpAndSettle();

    expect(find.byType(MatchScreen), findsOneWidget);
    // §9 (R11): событие видно только из пуш-слоя, и категория в нём — та
    // самая, по которой человек управляет тумблерами (§2.4).
    expect(
      analytics.parametersOf('push_opened'),
      {'category': 'favorite_team_goal'},
    );
  });

  testWidgets(
    'матч из пуша открыт поверх вкладки «Матчтар»: назад возвращает',
    (tester) async {
      // AC-3a.5: раньше `go` делал матч единственным экраном стека, и «назад»
      // закрывало приложение.
      final messaging = FakePushMessaging();
      await pumpApp(tester, tokens: _tokens, push: messaging);

      messaging.tap(_goal);
      await tester.pumpAndSettle();
      expect(find.byType(MatchScreen), findsOneWidget);

      await tester.tap(find.byType(BackButton));
      await tester.pumpAndSettle();

      expect(find.byType(MatchScreen), findsNothing);
      expect(find.widgetWithText(AppBar, 'Матчтар'), findsOneWidget);
    },
  );

  testWidgets('каналы Android создаются с именами из ARB', (tester) async {
    final channels = _RecordingChannels();
    await pumpApp(
      tester,
      language: 'ru',
      overrides: [notificationChannelsProvider.overrideWithValue(channels)],
    );

    expect(
      channels.synced.last,
      const NotificationChannelNames(
        match: 'События матчей',
        fantasy: 'Фэнтези',
      ),
    );
  });

  testWidgets('адрес, которого нет, приложение не роняет', (tester) async {
    await pumpApp(
      tester,
      push: FakePushMessaging(
        launch: const PushNotification(
          event: 'unknown_event',
          category: 'fantasy_deadline',
          title: 'Жаңалық',
          link: 'qfl://nowhere/13',
        ),
      ),
    );

    expect(find.byType(RouteNotFoundScreen), findsOneWidget);
  });

  testWidgets('пуш без адреса просто открывает приложение', (tester) async {
    await pumpApp(
      tester,
      push: FakePushMessaging(
        launch: const PushNotification(
          event: 'deadline_1h',
          category: 'fantasy_deadline',
          title: 'Тур жабылады',
        ),
      ),
    );

    // Стартовый экран гостя — матчи (§4.5), и пуш его не подменил.
    expect(find.byType(RouteNotFoundScreen), findsNothing);
    expect(find.widgetWithText(AppBar, 'Матчтар'), findsOneWidget);
  });

  testWidgets('пуш в открытом приложении показывается и ведёт на экран', (
    tester,
  ) async {
    final messaging = FakePushMessaging();
    await pumpApp(tester, tokens: _tokens, push: messaging);

    messaging.arrive(_goal);
    await tester.pumpAndSettle();

    expect(find.text('Қайраттың голы'), findsOneWidget);
    expect(find.text('1:0'), findsOneWidget);

    await tester.tap(find.text('Ашу'));
    await tester.pumpAndSettle();

    expect(find.byType(MatchScreen), findsOneWidget);
  });

  testWidgets('без конфигурации Firebase приложение открывается обычно', (
    tester,
  ) async {
    // Сборка без `google-services.json` (§11, R8) — это CI и всякий, кто
    // клонировал репозиторий.
    await pumpApp(tester, push: FakePushMessaging(configured: false));

    expect(find.widgetWithText(AppBar, 'Матчтар'), findsOneWidget);
  });
}
