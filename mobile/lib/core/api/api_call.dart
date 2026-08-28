import 'package:dio/dio.dart';
import 'package:qfl/core/api/api_exception.dart';

/// Выполняет запрос к API, переводя ошибки транспорта в [ApiException].
///
/// Через это оборачиваются вызовы сгенерированного клиента в репозиториях —
/// сам клиент переписывать нельзя, он собирается из схемы, а `DioException`
/// выше слоя данных подниматься не должен.
///
/// ```dart
/// final config = await callApi(() => api.v1.v1ConfigRetrieve());
/// ```
Future<T> callApi<T>(Future<T> Function() request) async {
  try {
    return await request();
  } on DioException catch (error) {
    throw ApiException.fromDio(error);
  }
}
