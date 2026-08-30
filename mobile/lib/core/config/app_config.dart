/// Настройки сборки, приходящие снаружи через `--dart-define`.
///
/// Прод-адрес в код не зашивается: релизная сборка обязана получить его явно,
/// а не унаследовать дефолт для разработки.
abstract final class AppConfig {
  /// Базовый адрес API без хвостового слэша.
  ///
  /// По умолчанию — локальный бэкенд, как его видят web-сборка и iOS-симулятор.
  /// Android-эмулятор ходит в хост-машину по другому адресу и запускается так:
  /// `--dart-define=QFL_API_BASE_URL=http://10.0.2.2:8000`
  /// (этот хост добавлен в `ALLOWED_HOSTS` бэкенда на этапе 1).
  static const apiBaseUrl = String.fromEnvironment(
    'QFL_API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );

  /// Сколько ждём установления соединения.
  static const connectTimeout = Duration(seconds: 10);

  /// Сколько ждём ответ после того, как соединение установлено.
  static const receiveTimeout = Duration(seconds: 10);
}
