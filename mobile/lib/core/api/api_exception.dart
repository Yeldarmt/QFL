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
        final response = error.response;
        final status = response?.statusCode ?? 0;
        // Конверт отказа разбирается раньше, чем код ответа: машинный код
        // говорит о причине больше, чем «400» или «404», и подпись
        // пользователю собирается именно по нему.
        return _domainErrorOf(response) ??
            (status == 404
                ? const ApiNotFound()
                : ApiBadStatus(statusCode: status));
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

/// Отказ по правилам предметной области: бэкенд назвал причину машинным кодом.
///
/// Отдельно от [ApiBadStatus] потому, что показывать их надо по-разному. «400»
/// пользователю не говорит ничего, и до этого класса весь фэнтези-слой отвечал
/// на перерасход бюджета и на четвёртого игрока из одного клуба одинаковым
/// «не удалось загрузить». Код же однозначен, и подпись к нему лежит в ARB
/// (`core/l10n/error_labels.dart`) — сообщение сервера пользователю не
/// показывается, оно русское, а интерфейс по умолчанию казахский (§3.1).
final class ApiDomainError extends ApiException {
  /// Создаёт отказ с машинным кодом [code].
  const ApiDomainError({
    required this.code,
    required this.statusCode,
    this.detail,
    this.fields,
    this.retryAfter,
  });

  /// Машинный код отказа: `budget_exceeded`, `round_locked`, `code_invalid`.
  ///
  /// По нему выбирается подпись. Незнакомый код — не повод молчать: подпись
  /// тогда общая, но факт отказа пользователь видит.
  final String code;

  /// HTTP-код ответа. Нужен, чтобы отличить отказ по правилу (400) от
  /// исчерпанной ставки (429) и от протухшего токена (401) при одинаковой
  /// форме тела.
  final int statusCode;

  /// Пояснение сервера. Для логов, админки и разбора инцидентов —
  /// **пользователю не показывается**.
  final String? detail;

  /// Сообщения по полям запроса, если отказ относится к полям.
  ///
  /// Здесь лежит готовый текст, а не код: DRF переводит стандартные валидаторы
  /// сам, а `code` каждого поля теряется в конверте (`config/exceptions.py`).
  /// Это второй канал локализации мимо ARB, принятый сознательно на kickoff
  /// этапа 1 недели 6: возврат кодов полей означал бы ломающее изменение формы
  /// `fields`, то есть `/api/v2` (§11). Форма показывает эти строки под своими
  /// полями ввода как есть.
  final Map<String, List<String>>? fields;

  /// Сколько ждать до следующей попытки, если сервер это назвал.
  ///
  /// Единственный источник — заголовок `Retry-After` на 429: DRF выставляет
  /// его сам, когда ставка исчерпана, и это точное время, а не догадка.
  /// Экран входа берёт его для паузы на кнопке повтора — иначе после отказа
  /// по ставке кнопка оживала бы через свои шестьдесят секунд и приносила
  /// второй такой же отказ.
  ///
  /// `null` означает «сервер не сказал», а не «ждать не нужно»: вызывающий
  /// остаётся на своей паузе.
  final Duration? retryAfter;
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

/// Разбирает конверт отказа `{code, detail, fields}`; `null` — тело не такое.
///
/// Ни одна ветка не бросает намеренно. Тело приходит с чужой стороны и бывает
/// каким угодно: HTML-страница nginx вместо JSON, пустой ответ, ошибка прокси.
/// Исключение здесь заменило бы понятный отказ бэкенда падением разбора —
/// поэтому непонятное тело означает «конверта нет», а вызывающий возвращается
/// к разбору по HTTP-коду.
ApiDomainError? _domainErrorOf(Response<Object?>? response) {
  final data = response?.data;
  if (data is! Map) return null;

  final code = data['code'];
  if (code is! String || code.isEmpty) return null;

  final detail = data['detail'];
  return ApiDomainError(
    code: code,
    statusCode: response?.statusCode ?? 0,
    detail: detail is String ? detail : null,
    fields: _fieldsOf(data['fields']),
    retryAfter: _retryAfterOf(response?.headers),
  );
}

/// Пауза из заголовка `Retry-After`; `null` — заголовка нет или он не
/// в секундах.
///
/// Разбираются только секунды. RFC 9110 разрешает и вторую форму — HTTP-дату, —
/// но DRF всегда пишет секунды (`Retry-After` он собирает из `Throttled.wait`),
/// и разбор даты означал бы код под форму, которой наш сервер не присылает.
/// Незнакомая форма поэтому даёт `null`, и вызывающий остаётся на своей паузе,
/// а не на нулевой.
///
/// Ноль и отрицательное — тоже `null`: «ждать не нужно» от исчерпанной ставки
/// не приходит, а пауза нулевой длины выглядела бы сломанной блокировкой.
Duration? _retryAfterOf(Headers? headers) {
  final raw = headers?.value('retry-after');
  final seconds = int.tryParse(raw?.trim() ?? '');
  return seconds == null || seconds <= 0 ? null : Duration(seconds: seconds);
}

/// Сообщения по полям из конверта; `null` — их нет или они не той формы.
///
/// Ожидается `{"phone": ["Слишком длинно."]}`. Значение не списком строк
/// приводится к строке, а не выбрасывается: показать «что-то не так с этим
/// полем» полезнее, чем промолчать, а форму ответа задаёт сервер, который
/// может её однажды уточнить.
Map<String, List<String>>? _fieldsOf(Object? raw) {
  if (raw is! Map) return null;

  final fields = <String, List<String>>{};
  for (final entry in raw.entries) {
    final key = entry.key;
    if (key is! String) continue;

    final value = entry.value;
    final messages = value is List
        ? [for (final item in value) '$item']
        : [if (value != null) '$value'];
    if (messages.isNotEmpty) fields[key] = messages;
  }
  return fields.isEmpty ? null : fields;
}

/// Сообщение сервера о конкретном поле запроса.
///
/// Здесь готовый текст, а не код: `fields` бэкенд отдаёт словами (DRF переводит
/// свои валидаторы сам), и это принятый сознательно второй канал локализации
/// мимо ARB — возврат кодов полей означал бы `/api/v2` (§11). Ровно то, что
/// предписывает докстрока [ApiDomainError.fields]: форма показывает эти строки
/// под своими полями ввода как есть.
///
/// Живёт здесь, а не в форме, потому что форм с полями ввода в приложении уже
/// две — вход по телефону и заведение команды, — и вторая успела разойтись с
/// первой: `fields` она не читала вовсе, и отказ обычного валидатора DRF
/// (длина имени команды) показывался общей подписью «что-то пошло не так»
/// вместо объяснения сервера.
extension ApiFieldMessage on ApiException? {
  /// Сообщение о поле [field]; `null` — отказ не об этом поле.
  String? fieldMessage(String field) {
    final self = this;
    if (self is! ApiDomainError) return null;
    return self.fields?[field]?.join(' ');
  }
}
