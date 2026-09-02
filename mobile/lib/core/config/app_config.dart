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

  /// Начало ссылки-приглашения в мини-лигу, до кода (§4.4).
  ///
  /// Здесь сборочная константа, а НЕ поле в `/config/`, и это обратно решению
  /// недели 6 про `apple_sign_in_enabled` — обратно осознанно. Там источником
  /// истины был сервер; здесь хост зашит в скомпилированные `intent-filter`
  /// (Android) и `CFBundleURLTypes` (iOS), сервер сменить его не может, и
  /// присланный сервером другой хост дал бы ссылку, которая молча не открывает
  /// приложение.
  ///
  /// По умолчанию — своя схема: она работает на устройстве без домена, без
  /// Apple Team ID и без релизного ключа, которых у проекта пока нет. Когда
  /// появится домен (лендинг недели 7), сборка получит
  /// `--dart-define=QFL_INVITE_LINK_BASE=https://<домен>/leagues/join/`, а
  /// разбор ссылки не изменится: `deepLinkLocation` читает путь, а не схему.
  static const inviteLinkBase = String.fromEnvironment(
    'QFL_INVITE_LINK_BASE',
    defaultValue: 'qfl://leagues/join/',
  );

  /// Сколько ждём установления соединения.
  static const connectTimeout = Duration(seconds: 10);

  /// Сколько ждём ответ после того, как соединение установлено.
  static const receiveTimeout = Duration(seconds: 10);
}
