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
  /// По умолчанию — своя схема: она работает без Universal Links, App Links и
  /// релизного ключа. Universal Links отложены до аккаунта заказчика (W14):
  /// бета-сборка закрытого теста живёт на временном Team ID. Тогда сборка
  /// получит `--dart-define=QFL_INVITE_LINK_BASE=https://<домен>/leagues/join/`, а
  /// разбор ссылки не изменится: `deepLinkLocation` читает путь, а не схему.
  static const inviteLinkBase = String.fromEnvironment(
    'QFL_INVITE_LINK_BASE',
    defaultValue: 'qfl://leagues/join/',
  );

  /// Адрес возврата после входа через Telegram (§4.5, неделя 12).
  ///
  /// Сборочной константой по той же причине, что [inviteLinkBase], и обратно
  /// решению про `telegram_client_id`: сам Client ID приходит из `/config/`,
  /// потому что им сервер включает и выключает вход, а вот схема возврата
  /// вкомпилирована в `intent-filter` (Android) и сменить её сервер не может
  /// — присланный им другой адрес дал бы возврат, который молча не открывает
  /// приложение.
  ///
  /// Адрес зарегистрирован в BotFather как Redirect URI бота. Когда появится
  /// домен и Universal Links, сборка получит
  /// `--dart-define=QFL_TELEGRAM_REDIRECT_URI=https://<домен>/telegram-login`.
  static const telegramRedirectUri = String.fromEnvironment(
    'QFL_TELEGRAM_REDIRECT_URI',
    defaultValue: 'qfl://telegram-login',
  );

  /// Версия приложения — то же, что `versionName` в сторе.
  ///
  /// Константой сборки, а не пакетом: прочитать НАСТОЯЩУЮ версию установленного
  /// приложения можно только платформенным каналом (`package_info_plus`), а
  /// §11 требует обходиться без зависимости там, где хватает своего. Цена —
  /// значение может разъехаться с `pubspec.yaml`, и ровно от этого стоит тест
  /// `test/core/config/app_version_test.dart`: он читает `version:` из
  /// `pubspec.yaml` и сверяет с дефолтом отсюда.
  ///
  /// Уезжает в `/devices/` при регистрации устройства и понадобится сверке
  /// `min_app_version` на этапе 9.
  static const appVersion = String.fromEnvironment(
    'QFL_APP_VERSION',
    defaultValue: '1.0.0',
  );

  /// Ключ клиента для закрытого стенда (этап 6 закрытого теста, AC-6.4).
  ///
  /// Стенд с медиа не публичен, а ни basic-auth, ни Cloudflare Access
  /// приложение пройти не может: правило Cloudflare пропускает к `/api/` и
  /// `/media/` только запросы с этим заголовком. Это не секрет в смысле
  /// безопасности — ключ извлекается из сборки, — а замок от случайного
  /// посетителя и поисковика. Пусто по умолчанию: обычная сборка заголовка не
  /// шлёт.
  static const clientKey = String.fromEnvironment('QFL_CLIENT_KEY');

  /// Заголовки, без которых закрытый стенд не отвечает: и API, и картинкам.
  static const Map<String, String> clientHeaders =
      clientKey == '' ? {} : {'X-QFL-Client': clientKey};

  /// Сколько ждём установления соединения.
  static const connectTimeout = Duration(seconds: 10);

  /// Сколько ждём ответ после того, как соединение установлено.
  static const receiveTimeout = Duration(seconds: 10);
}
