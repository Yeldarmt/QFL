import 'package:dio/dio.dart';

/// Ошибка обращения к API в терминах приложения, а не транспорта.
///
/// `DioException` дальше этого слоя не уходит: репозиториям и экранам нужно
/// различать «нет сети» (показать кеш с плашкой, §6.3) и «бэкенд ответил
/// ошибкой» (показать сообщение), а не разбирать `DioExceptionType`.
sealed class ApiException implements Exception {
  const ApiException();

  /// Переводит ошибку транспорта в ошибку приложения.
  factory ApiException.fromDio(DioException error) {
    switch (error.type) {
      case DioExceptionType.connectionTimeout:
      case DioExceptionType.sendTimeout:
      case DioExceptionType.receiveTimeout:
      case DioExceptionType.transformTimeout:
        return const ApiTimeout();
      case DioExceptionType.connectionError:
        return const ApiUnavailable();
      case DioExceptionType.badCertificate:
        return const ApiUnavailable();
      case DioExceptionType.cancel:
        return const ApiCancelled();
      case DioExceptionType.badResponse:
        final status = error.response?.statusCode ?? 0;
        return status == 404
            ? const ApiNotFound()
            : ApiBadStatus(statusCode: status);
      case DioExceptionType.unknown:
        // Обрыв соединения на web приходит именно сюда: браузер не отдаёт
        // причину, и Dio не может отличить его от прочих неизвестных сбоев.
        return error.error is Exception
            ? const ApiUnavailable()
            : const ApiUnexpected();
    }
  }
}

/// Соединение установить не удалось — самый частый случай офлайна.
final class ApiUnavailable extends ApiException {
  /// Создаёт ошибку недоступности.
  const ApiUnavailable();
}

/// Соединение есть, но ответа не дождались.
final class ApiTimeout extends ApiException {
  /// Создаёт ошибку таймаута.
  const ApiTimeout();
}

/// Запрошенной сущности нет: матч удалён, игрок больше не в справочнике.
final class ApiNotFound extends ApiException {
  /// Создаёт ошибку «не найдено».
  const ApiNotFound();
}

/// Бэкенд ответил кодом ошибки.
final class ApiBadStatus extends ApiException {
  /// Создаёт ошибку с кодом ответа бэкенда.
  const ApiBadStatus({required this.statusCode});

  /// HTTP-код, которым ответил бэкенд.
  final int statusCode;
}

/// Запрос отменён самим приложением — например, экран закрыли до ответа.
final class ApiCancelled extends ApiException {
  /// Создаёт ошибку отмены.
  const ApiCancelled();
}

/// Ничего из перечисленного: причину показывать пользователю нечем.
final class ApiUnexpected extends ApiException {
  /// Создаёт неопознанную ошибку.
  const ApiUnexpected();
}
