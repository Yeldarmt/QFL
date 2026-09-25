import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/auth/protected_paths.dart';

void main() {
  /// Пути, на которых бэкенд выписал `IsAuthenticated`.
  ///
  /// Список снят с кода: `grep permission_classes` по `backend/apps`
  /// (kickoff этапа 2 недели 6). Он ловит расхождение с сервером в обе
  /// стороны: забыли путь — пользователь получит `401` вместо данных;
  /// добавили лишний — на запрос без аккаунта уйдёт заголовок, и общий кеш
  /// ответа на бэкенде перестанет работать.
  const protected = [
    '/api/v1/me/',
    '/api/v1/fantasy/my-team/',
    '/api/v1/fantasy/my-team/squad/',
    '/api/v1/fantasy/my-team/chip/',
    '/api/v1/fantasy/rounds/25/points/',
    '/api/v1/fantasy/rounds/25/summary/',
    '/api/v1/fantasy/rounds/25/club-battle/',
    '/api/v1/fantasy/club-battle/standings/',
    '/api/v1/fantasy/leagues/',
    '/api/v1/fantasy/leagues/join/',
    '/api/v1/fantasy/leagues/7/standings/',
    '/api/v1/devices/detach/',
  ];

  /// Пути, открытые всем: справочная часть (§4.5) и публичное фэнтези.
  const public = [
    '/api/v1/config/',
    '/api/v1/matches/',
    '/api/v1/matches/live/',
    '/api/v1/standings/',
    '/api/v1/teams/',
    '/api/v1/players/',
    '/api/v1/auth/phone/request-code/',
    '/api/v1/auth/phone/verify/',
    '/api/v1/auth/refresh/',
    '/api/v1/fantasy/series/current/',
    '/api/v1/fantasy/players/',
  ];

  test('аккаунта требуют ровно защищённые пути', () {
    for (final path in protected) {
      expect(requiresAccount(path), isTrue, reason: '$path остался без токена');
    }
  });

  test('справочная часть и публичное фэнтези обходятся без аккаунта', () {
    for (final path in public) {
      expect(
        requiresAccount(path),
        isFalse,
        // Заголовок на `/matches/live/` убивает общий кеш ответа: бэкенд
        // держит его десять секунд, клиент опрашивает раз в тридцать.
        reason: '$path получил бы лишний Authorization',
      );
    }
  });

  test('строка запроса владельца пути не меняет', () {
    expect(requiresAccount('/api/v1/fantasy/players/?position=GK'), isFalse);
    expect(requiresAccount('/api/v1/fantasy/leagues/?cursor=abc'), isTrue);
  });

  test('регистрация устройства уходит от имени аккаунта, когда он есть', () {
    // Путь открыт гостю (`AllowAny`), но владельца устройства бэкенд берёт из
    // токена: без заголовка телефон вошедшего остаётся ничьим, и адресные
    // пуши — дедлайн тура и очки моих игроков — не доходят никому. Найдено на
    // реализации этапа 6: заголовок не ставился, потому что путь не требует
    // аккаунта.
    expect(requiresAccount('/api/v1/devices/'), isFalse);
    expect(sendsAccount('/api/v1/devices/'), isTrue);
  });

  test('публичные пути от имени аккаунта не ходят', () {
    for (final path in public) {
      expect(sendsAccount(path), isFalse, reason: '$path получил бы токен');
    }
  });

  test('похожий путь чужого раздела за защищённый не принимается', () {
    // `/players/` справочника и `/fantasy/players/` прайс-листа различаются
    // одним сегментом, а по правам — полностью.
    expect(requiresAccount('/api/v1/fantasy/rounds/'), isFalse);
    expect(requiresAccount('/api/v1/fantasy/rounds/25/'), isFalse);
    expect(requiresAccount('/api/v1/fantasy/leagues/join'), isFalse);
    expect(requiresAccount('/api/v1/fantasy/my-team/history/'), isFalse);
  });
}
