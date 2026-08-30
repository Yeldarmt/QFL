import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_exception.dart';

DioException _dioError(
  DioExceptionType type, {
  int? statusCode,
  Object? error,
}) {
  final request = RequestOptions(path: '/api/v1/config/');
  return DioException(
    requestOptions: request,
    type: type,
    error: error,
    response: statusCode == null
        ? null
        : Response<void>(requestOptions: request, statusCode: statusCode),
  );
}

void main() {
  group('ApiException.fromDio', () {
    test('обрыв соединения — это офлайн, а не ошибка бэкенда', () {
      // Экран матчей по этой ошибке показывает кеш с плашкой времени (§6.3),
      // поэтому она обязана отличаться от остальных.
      expect(
        ApiException.fromDio(_dioError(DioExceptionType.connectionError)),
        isA<ApiUnavailable>(),
      );
    });

    test('все три таймаута сводятся к одному', () {
      for (final type in [
        DioExceptionType.connectionTimeout,
        DioExceptionType.sendTimeout,
        DioExceptionType.receiveTimeout,
      ]) {
        expect(ApiException.fromDio(_dioError(type)), isA<ApiTimeout>());
      }
    });

    test('404 отличается от прочих кодов ошибки', () {
      expect(
        ApiException.fromDio(
          _dioError(DioExceptionType.badResponse, statusCode: 404),
        ),
        isA<ApiNotFound>(),
      );
    });

    test('код ошибки бэкенда доходит до вызывающего', () {
      final error = ApiException.fromDio(
        _dioError(DioExceptionType.badResponse, statusCode: 503),
      );

      expect(error, isA<ApiBadStatus>());
      expect((error as ApiBadStatus).statusCode, 503);
    });

    test('отмена запроса не выглядит сбоем сети', () {
      // Экран закрыли до ответа — показывать пользователю нечего.
      expect(
        ApiException.fromDio(_dioError(DioExceptionType.cancel)),
        isA<ApiCancelled>(),
      );
    });
  });

  group('callApi', () {
    test('ошибка транспорта наружу уходит уже как ApiException', () {
      // DioException выше слоя данных не поднимается: репозитории и экраны
      // разбирают ApiException, а не тип исключения библиотеки.
      expect(
        () => callApi<void>(
          () async => throw _dioError(DioExceptionType.connectionError),
        ),
        throwsA(isA<ApiUnavailable>()),
      );
    });

    test('успешный ответ возвращается как есть', () async {
      expect(await callApi(() async => 42), 42);
    });
  });
}
