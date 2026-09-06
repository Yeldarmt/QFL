import 'dart:async';

import 'package:firebase_analytics/firebase_analytics.dart';
import 'package:qfl/core/analytics/analytics.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/firebase/firebase_app.dart';

/// Отправитель событий в Firebase Analytics.
///
/// Firebase поднимает не сам, а общим [ensureFirebaseApp], и ждёт его внутри
/// отправки: событие может случиться на первом кадре (`app_open`), когда SDK
/// ещё не готов, и порядок «сначала поднять, потом слать» стоил бы гейта
/// старта — того самого, который `/config/` не делает нарочно.
class FirebaseAnalyticsSender implements Analytics {
  /// Создаёт отправитель.
  FirebaseAnalyticsSender();

  /// Событие уходит не дожидаясь ответа, и отказ гасится.
  ///
  /// `void` у всего интерфейса именно поэтому: отправка события — не часть
  /// действия человека, и ни один экран не имеет права её ждать. Отказ гасится
  /// по той же причине: аналитика, роняющая сохранение состава, — худшее, что
  /// она может сделать.
  @override
  void send(AnalyticsEvent event) => unawaited(_send(event));

  Future<void> _send(AnalyticsEvent event) async {
    try {
      if (!await ensureFirebaseApp()) return;
      await FirebaseAnalytics.instance.logEvent(
        name: event.name,
        // Пустая карта и отсутствие параметров для Firebase не одно и то же:
        // событие без параметров обязано уходить с `null`.
        parameters: event.parameters.isEmpty ? null : event.parameters,
      );
    } on Object {
      // Аналитика не имеет права ронять действие, из которого её позвали.
    }
  }
}
