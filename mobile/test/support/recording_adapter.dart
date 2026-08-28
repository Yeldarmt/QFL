import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

/// Транспорт-заглушка: запоминает ушедшие запросы и отдаёт заданный ответ.
///
/// Позволяет проверять то, что приложение добавляет к запросу (заголовки,
/// таймауты, адрес), не поднимая бэкенд.
class RecordingAdapter implements HttpClientAdapter {
  RecordingAdapter({
    this.body = const <String, dynamic>{},
    this.statusCode = 200,
  });

  /// Тело, которым отвечаем на любой запрос.
  final Object body;

  /// Код ответа.
  final int statusCode;

  /// Запросы в порядке отправки.
  final List<RequestOptions> requests = [];

  /// Последний ушедший запрос.
  RequestOptions get lastRequest => requests.last;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    return ResponseBody.fromString(
      jsonEncode(body),
      statusCode,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}
