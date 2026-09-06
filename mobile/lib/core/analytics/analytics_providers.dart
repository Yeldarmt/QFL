import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/analytics/analytics.dart';
import 'package:qfl/core/analytics/firebase_analytics_sender.dart';

/// Отправитель событий §9. В тестах подменяется — живого Firebase там нет.
final analyticsProvider = Provider<Analytics>(
  (ref) => FirebaseAnalyticsSender(),
);
