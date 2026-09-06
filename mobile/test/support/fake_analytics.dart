import 'package:qfl/core/analytics/analytics.dart';
import 'package:qfl/core/analytics/analytics_event.dart';

/// Аналитика, которая запоминает события вместо отправки.
///
/// Двойник, а не мока: §9 требует не «вызвали отправитель», а «событие ушло
/// ровно один раз и с ожидаемыми параметрами», и проверяется это списком, а не
/// счётчиком вызовов.
class FakeAnalytics implements Analytics {
  /// Отправленные события в порядке отправки.
  final List<AnalyticsEvent> events = [];

  /// Имена отправленных событий.
  List<String> get names => [for (final event in events) event.name];

  /// Параметры единственного события [name]; падает, если их не одно.
  Map<String, Object> parametersOf(String name) {
    final matching = events.where((event) => event.name == name);
    if (matching.length != 1) {
      throw StateError(
        'Событий «$name» отправлено ${matching.length}, ожидалось ровно одно',
      );
    }
    return matching.single.parameters;
  }

  /// Сколько раз отправлено событие [name].
  int countOf(String name) => names.where((it) => it == name).length;

  @override
  void send(AnalyticsEvent event) => events.add(event);
}
