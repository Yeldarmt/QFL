import 'package:qfl/core/api/api_exception.dart';

/// Когда провайдер данных повторяет упавший запрос.
///
/// Riverpod повторяет по умолчанию **любую** ошибку — до десяти раз с ростом
/// паузы, то есть около сорока секунд. Для ответа бэкенда это бессмысленно:
/// на `503` или `404` повтор ничего не меняет, а на слабой сети (§3.4) он
/// просто тратит трафик и батарею и держит экран в состоянии загрузки, вместо
/// того чтобы показать ошибку.
///
/// Повторяется поэтому только недоступность сети — случай, который проходит
/// сам, — и не более трёх раз.
Duration? retryNetworkFailures(int retryCount, Object error) {
  final isNetworkFailure = error is ApiUnavailable || error is ApiTimeout;
  if (!isNetworkFailure || retryCount >= 3) return null;

  return Duration(seconds: 1 << retryCount);
}
