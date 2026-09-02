import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/auth/protected_paths.dart';
import 'package:qfl/core/auth/token_store.dart';

import '../../support/fake_backend.dart';

const _myTeam = '/api/v1/fantasy/my-team/';
const _points = '/api/v1/fantasy/rounds/25/points/';
const _leagues = '/api/v1/fantasy/leagues/';
const _matches = '/api/v1/matches/';

void main() {
  late FakeBackend backend;
  late TokenStore tokens;
  late int expired;

  /// Клиент с интерсептором авторизации поверх заглушки бэкенда.
  ///
  /// Тот же `createDio`, что и в приложении: интерсептор проверяется в той
  /// сборке, в которой он поедет, а не в собранной руками рядом.
  Future<Dio> clientWith({
    TokenPair? saved,
    FakeBackend? adapter,
  }) async {
    FlutterSecureStorage.setMockInitialValues({
      if (saved != null) 'auth.access': saved.access,
      if (saved != null) 'auth.refresh': saved.refresh,
    });
    tokens = await TokenStore.open();
    backend = adapter ?? FakeBackend({});
    expired = 0;

    return createDio(tokens: tokens, onSessionExpired: () => expired++)
      ..httpClientAdapter = backend;
  }

  /// Ответ обновления: новая пара, `refresh` тоже новый — ротация включена.
  Map<String, Object?> rotatedPair({
    String access = 'a2',
    String refresh = 'r2',
  }) => {'access': access, 'refresh': refresh};

  group('заголовок Authorization', () {
    test('уходит только запросам, которым нужен аккаунт', () async {
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
      );
      backend.responses.addAll({_myTeam: <String, Object?>{}, _matches: []});

      await dio.get<void>(_myTeam);
      await dio.get<void>(_matches);

      expect(backend.requests.first.headers['Authorization'], 'Bearer a1');
      // Заголовок на справочной части убил бы общий кеш ответа на бэкенде.
      expect(
        backend.requests.last.headers.containsKey('Authorization'),
        isFalse,
      );
    });

    test('без сохранённой пары не ставится вовсе', () async {
      final dio = await clientWith();
      backend.responses[_myTeam] = <String, Object?>{};

      await dio.get<void>(_myTeam);

      expect(
        backend.requests.single.headers.containsKey('Authorization'),
        isFalse,
      );
    });
  });

  group('обновление по 401', () {
    test('протухший access меняется, запрос повторяется прозрачно', () async {
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
      );
      backend
        ..responses.addAll({
          _myTeam: {'id': 1},
          refreshPath: rotatedPair(),
        })
        ..statuses[_myTeam] = [401, 200];

      final response = await dio.get<Object?>(_myTeam);

      expect(response.statusCode, 200);
      expect(backend.requestsTo(refreshPath), 1);
      expect(backend.requestsTo(_myTeam), 2);
      // Повтор ушёл с новым токеном, иначе он снова получил бы 401.
      expect(backend.requests.last.headers['Authorization'], 'Bearer a2');
    });

    test('новая пара сохраняется целиком, включая refresh', () async {
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
      );
      backend
        ..responses.addAll({
          _myTeam: {'id': 1},
          refreshPath: rotatedPair(),
        })
        ..statuses[_myTeam] = [401, 200];

      await dio.get<Object?>(_myTeam);
      // Следующий запуск приложения читает хранилище заново: сохранись только
      // `access`, вход пришлось бы повторять по SMS — это прямые деньги.
      final reopened = await TokenStore.open();

      expect(reopened.current?.access, 'a2');
      expect(reopened.current?.refresh, 'r2');
    });

    test('три параллельных 401 складываются в одно обновление', () async {
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
      );
      backend
        ..responses.addAll({
          _myTeam: {'id': 1},
          _points: {'id': 2},
          _leagues: <Object?>[],
          refreshPath: rotatedPair(),
        })
        ..statuses.addAll({
          _myTeam: [401, 200],
          _points: [401, 200],
          _leagues: [401, 200],
        });

      await Future.wait([
        dio.get<Object?>(_myTeam),
        dio.get<Object?>(_points),
        dio.get<Object?>(_leagues),
      ]);

      // Три обновления при включённой ротации выдали бы три пары, из которых
      // сохранилась бы последняя, — два оставшихся refresh повисли бы зря.
      expect(backend.requestsTo(refreshPath), 1);
    });
  });

  group('отвергнутое обновление', () {
    test('стирает токены и гасит сессию', () async {
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
      );
      backend
        ..responses[_myTeam] = {'id': 1}
        ..statuses.addAll({
          _myTeam: [401],
          refreshPath: [401],
        });

      await expectLater(
        dio.get<Object?>(_myTeam),
        throwsA(isA<DioException>()),
      );

      expect(tokens.hasSession, isFalse);
      expect(expired, 1);
      // Второго круга обновления нет: иначе просроченный refresh крутил бы
      // запросы бесконечно.
      expect(backend.requestsTo(refreshPath), 1);
    });

    test('повторный 401 на повторе второго обновления не запускает', () async {
      // Так выглядит отключённый администратором аккаунт: пара обновляется,
      // но данные всё равно закрыты.
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
      );
      backend
        ..responses.addAll({
          _myTeam: {'id': 1},
          refreshPath: rotatedPair(),
        })
        ..statuses[_myTeam] = [401, 401];

      await expectLater(
        dio.get<Object?>(_myTeam),
        throwsA(isA<DioException>()),
      );

      expect(backend.requestsTo(refreshPath), 1);
      expect(backend.requestsTo(_myTeam), 2);
    });

    test('ошибка сервера при обновлении токены сохраняет', () async {
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
      );
      backend
        ..responses[_myTeam] = {'id': 1}
        ..statuses.addAll({
          _myTeam: [401],
          refreshPath: [503],
        });

      await expectLater(
        dio.get<Object?>(_myTeam),
        throwsA(isA<DioException>()),
      );

      // Пятисотка — это сбой на сервере, а не мёртвый refresh: разлогинивать
      // за неё значит требовать повторный вход по SMS на пустом месте.
      expect(tokens.hasSession, isTrue);
      expect(expired, 0);
    });

    test('обрыв сети при обновлении токены сохраняет', () async {
      final dio = await clientWith(
        saved: const TokenPair(access: 'a1', refresh: 'r1'),
        adapter: _RefreshOffline({
          _myTeam: {'id': 1},
        }),
      );
      backend.statuses[_myTeam] = [401];

      await expectLater(
        dio.get<Object?>(_myTeam),
        throwsA(isA<DioException>()),
      );

      // Офлайн проходит сам, и токены переживут его: §3.4 требует, чтобы
      // приложение работало в метро, а не выбрасывало из аккаунта.
      expect(tokens.hasSession, isTrue);
      expect(expired, 0);
    });
  });
}

/// Заглушка, у которой до обновления токена не доезжает сеть.
///
/// Отдельным классом, потому что `offline` у [FakeBackend] выключает сеть
/// целиком, а здесь нужен ровно один недоехавший запрос.
class _RefreshOffline extends FakeBackend {
  _RefreshOffline(super.responses);

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) {
    if (options.path == refreshPath) {
      requests.add(options);
      throw DioException.connectionError(
        requestOptions: options,
        reason: 'сеть пропала посреди обновления',
      );
    }
    return super.fetch(options, requestStream, cancelFuture);
  }
}
