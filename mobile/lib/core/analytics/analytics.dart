import 'package:qfl/core/analytics/analytics_event.dart';

/// Отправитель событий аналитики (§9).
///
/// Интерфейс, а не прямые вызовы Firebase по экранам: события уходят из
/// контроллеров и провайдеров, и тест обязан их видеть, не поднимая Firebase,
/// которого в тестах нет. Тот же приём, которым подменяются канал пушей и
/// системный лист шеринга.
// Тип с единственным методом здесь именно тип: у него две реализации, обе со
// своим поведением (`FirebaseAnalyticsSender` ждёт поднятия SDK, двойник в
// тестах копит события), и подменяются они провайдером, а не функцией.
// ignore: one_member_abstracts
abstract interface class Analytics {
  /// Отправляет [event].
  void send(AnalyticsEvent event);
}

/// Заглушка: события никуда не уходят.
///
/// Ею подменяется аналитика в тестах — живого Firebase там нет, а тест, который
/// события проверяет, ставит вместо неё свой двойник. Сборке без Firebase она
/// не нужна: `FirebaseAnalyticsSender` в таком случае молчит сам, потому что
/// `ensureFirebaseApp` отвечает отказом (браузер, отсутствие
/// `google-services.json`).
class SilentAnalytics implements Analytics {
  /// Создаёт заглушку.
  const SilentAnalytics();

  @override
  void send(AnalyticsEvent event) {}
}
