import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/push/push_notification.dart';

void main() {
  test('пуш собирается из того, что кладёт бэкенд', () {
    final push = PushNotification.fromMessage(
      data: const {
        'event': 'favorite_team_goal',
        'category': 'favorite_team_goal',
        'link': 'qfl://matches/42',
        'topic': 'team_13_goals',
      },
      title: 'Қайраттың голы',
      body: '1:0',
    );

    expect(push.event, 'favorite_team_goal');
    expect(push.category, 'favorite_team_goal');
    expect(push.link, 'qfl://matches/42');
    // Топик — ключ группировки аналитики §9, а не подписка: отправка адресная
    // (решение 1 kickoff этапа 3).
    expect(push.topic, 'team_13_goals');
    expect(push.title, 'Қайраттың голы');
    expect(push.body, '1:0');
  });

  test('пуш без части полей не роняет разбор', () {
    // Версия бэкенда, которая ещё не кладёт поле, или пуш из консоли Firebase.
    final push = PushNotification.fromMessage(data: const {'event': 42});

    expect(push.event, '');
    expect(push.link, isNull);
    expect(push.topic, isNull);
    expect(push.title, '');
  });

  test('пустая строка адресом не считается', () {
    // Иначе `Uri.parse('')` дал бы адрес `/`, то есть пуш подменял бы
    // человеку экран стартовым без всякой причины.
    final push = PushNotification.fromMessage(data: const {'link': ''});

    expect(push.link, isNull);
  });
}
