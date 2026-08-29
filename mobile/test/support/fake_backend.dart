import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';

/// Транспорт-заглушка, отвечающая по путям API.
///
/// В отличие от `RecordingAdapter`, который отдаёт один ответ на любой запрос,
/// экрану матчей нужны сразу три эндпоинта — туры, матчи тура и живой счёт, —
/// и они должны отвечать по-разному.
class FakeBackend implements HttpClientAdapter {
  /// Создаёт заглушку с ответами по путям.
  FakeBackend(this.responses);

  /// Ответ на путь: `/api/v1/matches/rounds/` и подобные.
  final Map<String, Object?> responses;

  /// Пути, на которых заглушка отвечает ошибкой сервера.
  final Set<String> failing = {};

  /// Пути, отвечающие по-разному на последовательные запросы, — так
  /// проверяется листание по курсору и обновление живого счёта.
  final Map<String, List<Object?>> sequences = {};

  /// Сети нет: любой запрос падает так же, как при выключенном интернете.
  bool offline = false;

  /// Сеть медленная: ответ приходит с задержкой (§3.4).
  ///
  /// Нужна, чтобы отличить «экран нарисован из кеша» от «экран дождался
  /// сети»: на мгновенном ответе эти два случая выглядят одинаково.
  Duration? delay;

  /// Ушедшие запросы в порядке отправки.
  final List<RequestOptions> requests = [];

  /// Сколько запросов ушло на путь [path].
  int requestsTo(String path) =>
      requests.where((request) => request.path == path).length;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);

    if (offline) {
      throw DioException.connectionError(
        requestOptions: options,
        reason: 'офлайн в тесте',
      );
    }

    if (delay case final delay?) await Future<void>.delayed(delay);

    final path = options.path;
    if (failing.contains(path)) {
      return ResponseBody.fromString('{}', 503, headers: _jsonHeaders);
    }

    final sequence = sequences[path];
    final body = sequence == null
        ? responses[path]
        // Последний ответ повторяется: тест задаёт ровно столько шагов,
        // сколько проверяет, и не обязан описывать хвост.
        : sequence[(requestsTo(path) - 1).clamp(0, sequence.length - 1)];
    if (body == null) {
      return ResponseBody.fromString('{}', 404, headers: _jsonHeaders);
    }

    return ResponseBody.fromString(
      jsonEncode(body),
      200,
      headers: _jsonHeaders,
    );
  }

  @override
  void close({bool force = false}) {}

  static const Map<String, List<String>> _jsonHeaders = {
    Headers.contentTypeHeader: [Headers.jsonContentType],
  };
}
