import 'package:dio/dio.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/api/models/token_refresh_request.dart';
import 'package:qfl/core/auth/protected_paths.dart';
import 'package:qfl/core/auth/token_store.dart';

/// Подставляет `Authorization` и обновляет протухшую пару токенов.
///
/// Заголовок ставится только запросам из [requiresAccount] — почему не всем
/// подряд, написано там же. Обновление по `401` прозрачно для вызывающего:
/// запрос повторяется с новым `access`, и экран не узнаёт, что токен успел
/// протухнуть.
class AuthInterceptor extends Interceptor {
  /// Создаёт интерсептор поверх [tokens].
  ///
  /// [dio] — тот же клиент, в который интерсептор ставится: им и обновляется
  /// пара, и повторяется запрос. Второй `Dio` ради обновления не заводится —
  /// он разошёлся бы с первым базовым адресом, таймаутами и подменой
  /// транспорта в тестах.
  AuthInterceptor({
    required this.tokens,
    required this.dio,
    required this.onSessionExpired,
  });

  /// Отметка «этот запрос уже повторяли».
  ///
  /// Без неё повторный `401` на повторе — например, когда аккаунт отключили
  /// администратором, — запускал бы обновление снова и снова.
  static const _retriedKey = 'auth.retried';

  /// Пара токенов текущего входа.
  final TokenStore tokens;

  /// Клиент, в котором стоит интерсептор.
  final Dio dio;

  /// Вызывается, когда бэкенд отверг обновление и вход больше не действует.
  final void Function() onSessionExpired;

  /// Идущее обновление, общее на все запросы.
  ///
  /// Три параллельных `401` (экран фэнтези открывает состав, трансферы и
  /// очки сразу) обязаны сложиться в **одно** обращение к `auth/refresh/`.
  /// Три отдельных при включённой ротации выдали бы три пары, из которых
  /// сохранилась бы последняя, а два предыдущих `refresh` остались бы
  /// висеть невостребованными.
  Future<String?>? _refreshing;

  @override
  void onRequest(RequestOptions options, RequestInterceptorHandler handler) {
    final access = tokens.current?.access;
    if (access != null && requiresAccount(options.path)) {
      options.headers['Authorization'] = 'Bearer $access';
    }
    handler.next(options);
  }

  @override
  Future<void> onError(
    DioException err,
    ErrorInterceptorHandler handler,
  ) async {
    if (!_shouldRefresh(err)) {
      handler.next(err);
      return;
    }

    final refresh = tokens.current?.refresh;
    if (refresh == null) {
      handler.next(err);
      return;
    }

    final access = await _refreshAccess(refresh);
    if (access == null) {
      handler.next(err);
      return;
    }

    final options = err.requestOptions
      ..headers['Authorization'] = 'Bearer $access'
      ..extra[_retriedKey] = true;
    try {
      // `fetch` прогоняет цепочку интерсепторов заново, поэтому повтор
      // обязан быть идемпотентным. Он такой и есть: заголовок здесь
      // проставлен тем же новым токеном, что подставит `onRequest`, а
      // отметка повтора не даёт второму `401` уйти на обновление по кругу.
      handler.resolve(await dio.fetch<dynamic>(options));
    } on DioException catch (error) {
      handler.next(error);
    }
  }

  bool _shouldRefresh(DioException err) {
    final options = err.requestOptions;
    return err.response?.statusCode == 401 &&
        // Отказ самого обновления обновлением не лечится.
        options.path != refreshPath &&
        options.extra[_retriedKey] != true &&
        requiresAccount(options.path);
  }

  Future<String?> _refreshAccess(String refresh) =>
      _refreshing ??= _performRefresh(refresh)
          .whenComplete(() => _refreshing = null);

  Future<String?> _performRefresh(String refresh) async {
    final Response<Object?> response;
    try {
      response = await dio.post<Object?>(
        refreshPath,
        data: TokenRefreshRequest(refresh: refresh).toJson(),
      );
    } on DioException catch (error) {
      await _expireIfRejected(error);
      return null;
    }

    // Тело разбирается по полям, а не `TokenPair.fromJson`: ответ приходит с
    // чужой стороны и бывает каким угодно — страницей прокси, пустотой,
    // ошибкой шлюза. Исключение разбора здесь стоило бы пользователю входа.
    final data = response.data;
    final access = data is Map ? data['access'] : null;
    final rotated = data is Map ? data['refresh'] : null;
    if (access is! String || rotated is! String) return null;

    // Сохраняются оба: ротация включена, и старый `refresh` рано или поздно
    // перестанет приниматься.
    await tokens.save(TokenPair(access: access, refresh: rotated));
    return access;
  }

  /// Стирает пару, если обновление именно **отвергнуто**, а не не доехало.
  ///
  /// Разница дорогая: `401` означает мёртвый `refresh` и честный возврат на
  /// экран входа, а обрыв связи в метро проходит сам. Стереть токены на
  /// обрыве значит потребовать повторный вход по SMS, то есть заплатить за
  /// сообщение (§6.3) там, где достаточно было подождать сеть.
  Future<void> _expireIfRejected(DioException error) async {
    final status = error.response?.statusCode;
    if (status != 400 && status != 401) return;

    await tokens.clear();
    onSessionExpired();
  }
}
