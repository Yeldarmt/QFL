import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_exception.dart';

DioException _dioError(
  DioExceptionType type, {
  int? statusCode,
  Object? error,
  Object? data,
  Map<String, List<String>>? headers,
}) {
  final request = RequestOptions(path: '/api/v1/config/');
  return DioException(
    requestOptions: request,
    type: type,
    error: error,
    response: statusCode == null
        ? null
        : Response<Object?>(
            requestOptions: request,
            statusCode: statusCode,
            data: data,
            headers: headers == null ? null : Headers.fromMap(headers),
          ),
  );
}

/// Ответ бэкенда на отказ — конверт `{code, detail, fields}`.
DioException _refusal(
  String code, {
  int status = 400,
  Object? fields,
  String? retryAfter,
}) => _dioError(
  DioExceptionType.badResponse,
  statusCode: status,
  data: {
    'code': code,
    'detail': 'Текст для логов, пользователю не показывается.',
    'fields': fields,
  },
  headers: retryAfter == null ? null : {'Retry-After': [retryAfter]},
);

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

  group('ApiException.fromDio — конверт отказа', () {
    test('машинный код доезжает до вызывающего', () {
      // До этого класса перерасход бюджета и четвёртый игрок из одного клуба
      // приходили на экран одинаковым ApiBadStatus(400).
      final error = ApiException.fromDio(_refusal('club_limit'));

      expect(error, isA<ApiDomainError>());
      expect((error as ApiDomainError).code, 'club_limit');
      expect(error.statusCode, 400);
    });

    test('код важнее HTTP-статуса: 404 с кодом — тоже доменный отказ', () {
      // `team_not_found` и `round_not_found` бэкенд бросает через NotFound,
      // то есть кодом 404. Свести их к ApiNotFound значило бы потерять
      // причину, ради которой сервер её и назвал.
      final error =
          ApiException.fromDio(_refusal('round_not_found', status: 404));

      expect(error, isA<ApiDomainError>());
      expect((error as ApiDomainError).code, 'round_not_found');
    });

    test('404 без конверта остаётся ApiNotFound', () {
      expect(
        ApiException.fromDio(
          _dioError(DioExceptionType.badResponse, statusCode: 404),
        ),
        isA<ApiNotFound>(),
      );
    });

    test('исчерпанная ставка отличается статусом при том же виде тела', () {
      // 429 от 400 отличается только статусом: экран входа по нему решает,
      // предлагать ли повтор сразу или через паузу.
      final error =
          ApiException.fromDio(_refusal('sms_quota_exceeded', status: 429));

      expect((error as ApiDomainError).statusCode, 429);
    });

    test('сообщения по полям сохраняются под своими именами', () {
      final error = ApiException.fromDio(
        _refusal('invalid', fields: {
          'phone': ['Слишком длинно.'],
        }),
      );

      expect((error as ApiDomainError).fields, {
        'phone': ['Слишком длинно.'],
      });
    });

    test('detail сохраняется, но он не для пользователя', () {
      // Текст сервера русский, интерфейс по умолчанию казахский (§3.1) —
      // поле существует для логов и разбора инцидентов.
      final error = ApiException.fromDio(_refusal('round_locked'));

      expect((error as ApiDomainError).detail, isNotNull);
    });

    group('тело не того вида не роняет разбор', () {
      test('HTML вместо JSON', () {
        // Страница nginx или отладочная страница DRF вместо тела ответа.
        final error = ApiException.fromDio(
          _dioError(
            DioExceptionType.badResponse,
            statusCode: 502,
            data: '<html><body>502 Bad Gateway</body></html>',
          ),
        );

        expect(error, isA<ApiBadStatus>());
        expect((error as ApiBadStatus).statusCode, 502);
      });

      test('пустое тело', () {
        expect(
          ApiException.fromDio(
            _dioError(DioExceptionType.badResponse, statusCode: 400),
          ),
          isA<ApiBadStatus>(),
        );
      });

      test('объект без поля code', () {
        expect(
          ApiException.fromDio(
            _dioError(
              DioExceptionType.badResponse,
              statusCode: 400,
              data: {'detail': 'Что-то пошло не так'},
            ),
          ),
          isA<ApiBadStatus>(),
        );
      });

      test('code не строкой', () {
        expect(
          ApiException.fromDio(
            _dioError(
              DioExceptionType.badResponse,
              statusCode: 400,
              data: {'code': 42},
            ),
          ),
          isA<ApiBadStatus>(),
        );
      });

      test('code пустой строкой', () {
        expect(
          ApiException.fromDio(
            _dioError(
              DioExceptionType.badResponse,
              statusCode: 400,
              data: {'code': ''},
            ),
          ),
          isA<ApiBadStatus>(),
        );
      });

      test('fields не той формы: отказ доменный, поля отброшены', () {
        final error = ApiException.fromDio(
          _dioError(
            DioExceptionType.badResponse,
            statusCode: 400,
            data: {'code': 'squad_size', 'fields': 'не словарь'},
          ),
        );

        expect((error as ApiDomainError).code, 'squad_size');
        expect(error.fields, isNull);
      });

      test('fields со значением не списком приводится к строке', () {
        // Форму ответа задаёт сервер и однажды может её уточнить: показать
        // «что-то не так с этим полем» полезнее, чем промолчать.
        final error = ApiException.fromDio(
          _dioError(
            DioExceptionType.badResponse,
            statusCode: 400,
            data: {
              'code': 'invalid',
              'fields': {'name': 'Одной строкой'},
            },
          ),
        );

        expect((error as ApiDomainError).fields, {
          'name': ['Одной строкой'],
        });
      });

      test('fields: null оставляет поля пустыми', () {
        // Доменный отказ говорит о состоянии, а не о поле: бэкенд ставит там
        // null намеренно (`config/exceptions.py`).
        final error = ApiException.fromDio(_refusal('chip_spent'));

        expect((error as ApiDomainError).fields, isNull);
      });
    });

    test('офлайн не подменяется доменным разбором', () {
      // У обрыва соединения ответа нет вовсе — разбирать нечего, и подпись
      // обязана остаться офлайновой.
      expect(
        ApiException.fromDio(_dioError(DioExceptionType.connectionError)),
        isA<ApiUnavailable>(),
      );
    });
  });

  group('Retry-After', () {
    ApiDomainError parse(String? header) => ApiException.fromDio(
          _refusal('throttled', status: 429, retryAfter: header),
        ) as ApiDomainError;

    test('секунды из заголовка доезжают паузой', () {
      // Экран входа держит на этой паузе кнопку повтора: своя минута после
      // отказа по ставке привела бы ко второму такому же отказу.
      expect(parse('300').retryAfter, const Duration(seconds: 300));
    });

    test('пробелы вокруг значения не мешают', () {
      expect(parse(' 45 ').retryAfter, const Duration(seconds: 45));
    });

    test('без заголовка паузы нет', () {
      // `null` означает «сервер не сказал», и вызывающий остаётся на своей
      // паузе — а не на нулевой.
      expect(parse(null).retryAfter, isNull);
    });

    test('HTTP-дата вместо секунд не разбирается', () {
      // RFC разрешает и такую форму, но DRF её не присылает. Разбор даты был
      // бы кодом под форму, которой наш сервер не отдаёт; вместо неверной
      // паузы вызывающий получает `null`.
      expect(parse('Wed, 01 Sep 2026 12:00:00 GMT').retryAfter, isNull);
    });

    test('ноль и отрицательное игнорируются', () {
      // Пауза нулевой длины на кнопке выглядела бы сломанной блокировкой.
      expect(parse('0').retryAfter, isNull);
      expect(parse('-5').retryAfter, isNull);
    });

    test('отказ по правилу приходит без паузы', () {
      // Заголовок ставит только throttle: у отказа по бизнес-правилу
      // повторять нечего, и ждать тоже нечего.
      final refusal =
          ApiException.fromDio(_refusal('code_invalid')) as ApiDomainError;

      expect(refusal.retryAfter, isNull);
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
