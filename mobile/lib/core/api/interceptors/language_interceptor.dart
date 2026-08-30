import 'package:dio/dio.dart';
import 'package:qfl/core/l10n/app_language.dart';

/// Проставляет каждому запросу `Accept-Language` текущего языка приложения.
///
/// Локализация справочных данных живёт на бэкенде: клубы, турниры и зоны
/// таблицы приходят уже на нужном языке (§2.3), и заголовок — единственный
/// способ его сообщить.
///
/// Язык берётся не из поля, а из функции: до этапа 3 это системная локаль,
/// после — выбор пользователя, и подменяется он без переподключения Dio.
class LanguageInterceptor extends Interceptor {
  /// Функция языка спрашивается на каждом запросе, а не один раз.
  const LanguageInterceptor(this._currentLanguage);

  final AppLanguage Function() _currentLanguage;

  @override
  void onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) {
    options.headers['Accept-Language'] = _currentLanguage().code;
    handler.next(options);
  }
}
