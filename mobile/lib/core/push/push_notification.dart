import 'package:flutter/foundation.dart';

/// Пуш, доехавший до приложения.
///
/// Текст в закрытом приложении рисует система из блока `notification`, а всё
/// остальное едет в `data`, которую собирает бэкенд
/// (`apps/devices/delivery.py:290`): код повода, категория тумблера §2.4,
/// адрес экрана и имя топика §6.4. Приложение эти поля только читает —
/// собирать текст пуша на клиенте нечем и не нужно (решение 3 kickoff
/// этапа 3: `title`/`body` уходят готовыми).
@immutable
class PushNotification {
  /// Создаёт пуш.
  const PushNotification({
    required this.event,
    required this.category,
    this.title = '',
    this.body = '',
    this.link,
    this.topic,
  });

  /// Собирает пуш из полей сообщения FCM.
  ///
  /// Отсутствующее поле не считается аварией: пуш мог прийти от версии
  /// бэкенда, которая его ещё не кладёт, и падать из-за этого приложение не
  /// имеет права. Не хватит адреса — пуш просто не откроет экран.
  factory PushNotification.fromMessage({
    required Map<String, dynamic> data,
    String? title,
    String? body,
  }) {
    String? field(String key) {
      final value = data[key];
      return value is String && value.isNotEmpty ? value : null;
    }

    return PushNotification(
      event: field('event') ?? '',
      category: field('category') ?? '',
      title: title ?? '',
      body: body ?? '',
      link: field('link'),
      topic: field('topic'),
    );
  }

  /// Код повода: `deadline_1h`, `favorite_team_goal` и прочие из реестра
  /// `apps/devices/push_events.py`.
  final String event;

  /// Категория тумблера §2.4, к которой повод относится.
  final String category;

  /// Заголовок, собранный бэкендом на языке устройства.
  final String title;

  /// Текст, собранный бэкендом на языке устройства.
  final String body;

  /// Куда ведёт пуш: `qfl://fantasy`, `qfl://matches/42`. `null` — некуда.
  final String? link;

  /// Имя топика §6.4 — ключ группировки для аналитики §9, не подписка:
  /// отправка адресная (решение 1 kickoff этапа 3).
  final String? topic;

  @override
  bool operator ==(Object other) =>
      other is PushNotification &&
      other.event == event &&
      other.category == category &&
      other.title == title &&
      other.body == body &&
      other.link == link &&
      other.topic == topic;

  @override
  int get hashCode => Object.hash(event, category, title, body, link, topic);

  @override
  String toString() => 'PushNotification($event, link: $link)';
}
