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

  /// Коды ответа по путям, по одному на последовательные запросы.
  ///
  /// Нужны для протухшего токена: путь отвечает `401`, а после обновления —
  /// `200`, и это единственный способ проверить, что запрос действительно
  /// повторился. Последний код в списке повторяется, как и в [sequences].
  final Map<String, List<int>> statuses = {};

  /// Пути, отвечающие по-разному на последовательные запросы, — так
  /// проверяется листание по курсору и обновление живого счёта.
  final Map<String, List<Object?>> sequences = {};

  /// Пути, ответ которых считается по запросу.
  ///
  /// Нужны там, где бэкенд отвечает присланным: регистрация устройства
  /// возвращает его новое состояние, и статичный ответ откатывал бы в тесте
  /// только что сделанную правку — то есть проверял бы заглушку, а не экран.
  final Map<String, Object? Function(RequestOptions request)> handlers = {};

  /// Заголовки ответа по путям — сверх `Content-Type`.
  ///
  /// Нужны исчерпанной ставке: паузу до следующей попытки сервер называет
  /// заголовком `Retry-After`, и без него обратный отсчёт на кнопке повтора
  /// проверялся бы только на своей паузе, а не на серверной.
  final Map<String, Map<String, List<String>>> headers = {};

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

    final handler = handlers[path];
    final sequence = sequences[path];
    final body = handler != null
        ? handler(options)
        : sequence == null
        ? responses[path]
        // Последний ответ повторяется: тест задаёт ровно столько шагов,
        // сколько проверяет, и не обязан описывать хвост.
        : sequence[_step(path, sequence.length)];

    final codes = statuses[path];
    final status = codes == null
        ? (body == null ? 404 : 200)
        : codes[_step(path, codes.length)];

    return ResponseBody.fromString(
      body == null ? '{}' : jsonEncode(body),
      status,
      headers: {..._jsonHeaders, ...?headers[path]},
    );
  }

  /// Номер шага для пути: который это по счёту запрос, но не дальше конца.
  int _step(String path, int length) =>
      (requestsTo(path) - 1).clamp(0, length - 1);

  @override
  void close({bool force = false}) {}

  static const Map<String, List<String>> _jsonHeaders = {
    Headers.contentTypeHeader: [Headers.jsonContentType],
  };
}
