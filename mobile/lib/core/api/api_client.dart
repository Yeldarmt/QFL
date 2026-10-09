import 'package:dio/dio.dart';
import 'package:qfl/api/qfl_api.dart';
import 'package:qfl/core/api/interceptors/auth_interceptor.dart';
import 'package:qfl/core/api/interceptors/language_interceptor.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/l10n/app_language.dart';

/// Собирает клиент API: настроенный [Dio] плюс сгенерированный [QflApi].
///
/// Сам [QflApi] генерируется `make gen-api` и ничего не знает ни про адрес
/// бэкенда, ни про язык — всё, что добавляется к запросам, живёт здесь.
QflApi createApiClient({
  String baseUrl = AppConfig.apiBaseUrl,
  AppLanguage Function()? currentLanguage,
  TokenStore? tokens,
  void Function()? onSessionExpired,
}) =>
    QflApi(
      createDio(
        baseUrl: baseUrl,
        currentLanguage: currentLanguage,
        tokens: tokens,
        onSessionExpired: onSessionExpired,
      ),
      baseUrl: baseUrl,
    );

/// Транспорт для [createApiClient]; отдельно — чтобы подменять в тестах.
///
/// [tokens] не обязателен: без него клиент ходит только за справочной частью,
/// и таким он собирается в тестах, которым аккаунт не нужен вовсе.
Dio createDio({
  String baseUrl = AppConfig.apiBaseUrl,
  AppLanguage Function()? currentLanguage,
  TokenStore? tokens,
  void Function()? onSessionExpired,
}) {
  final dio = Dio(
    BaseOptions(
      baseUrl: baseUrl,
      connectTimeout: AppConfig.connectTimeout,
      receiveTimeout: AppConfig.receiveTimeout,
      // Ответы разбираются сгенерированными моделями, а не вручную:
      // JSON запрашиваем явно, чтобы бэкенд не отдал HTML-страницу DRF.
      headers: {'Accept': 'application/json', ...AppConfig.clientHeaders},
    ),
  )..interceptors.add(
      // Дефолт — казахский, а НЕ язык системы (§2.3): на устройстве с
      // русской локалью приложение остаётся казахским и лишь предлагает
      // переключиться.
      // Само предложение и переключатель — этап 3, там же сюда придёт выбор
      // пользователя.
      LanguageInterceptor(currentLanguage ?? () => AppLanguage.fallback),
    );

  if (tokens != null) {
    // Повтор после обновления токена уходит через `dio.fetch`, а тот
    // собирает цепочку интерсепторов заново — и языковой, и этот увидят
    // повторный запрос ровно так же, как первый.
    dio.interceptors.add(
      AuthInterceptor(
        tokens: tokens,
        dio: dio,
        onSessionExpired: onSessionExpired ?? () {},
      ),
    );
  }

  return dio;
}
