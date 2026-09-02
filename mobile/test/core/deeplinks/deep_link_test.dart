import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/deeplinks/deep_link.dart';

void main() {
  group('разбор входящей ссылки', () {
    test('своя схема: хост возвращается в путь', () {
      // Главное, из-за чего эта функция существует: `Uri` разбирает
      // `qfl://leagues/join/ABC` так, что хостом становится `leagues`, а путём
      // — только `/join/ABC`. Без восстановления роутер искал бы `/join/ABC`,
      // которого нет, и ссылка-приглашение вела бы в никуда.
      expect(
        deepLinkLocation(Uri.parse('qfl://leagues/join/ABC123')),
        '/leagues/join/ABC123',
      );
    });

    test('своя схема с пустым authority разбирается так же', () {
      expect(
        deepLinkLocation(Uri.parse('qfl:///leagues/join/ABC123')),
        '/leagues/join/ABC123',
      );
    });

    test('https: домен отбрасывается, путь остаётся', () {
      // Так поедет ссылка, когда на неделе 7 появится домен. Разбор при этом
      // не меняется — в этом и смысл: он читает путь, а не схему.
      expect(
        deepLinkLocation(Uri.parse('https://qfl.kz/leagues/join/ABC123')),
        '/leagues/join/ABC123',
      );
    });

    test('хвостовой слэш не даёт лишнего сегмента', () {
      expect(
        deepLinkLocation(Uri.parse('qfl://leagues/join/')),
        '/leagues/join',
      );
    });

    test('запрос и фрагмент переносятся', () {
      // Ссылка-приглашение их не использует, но диплинки из пушей недели 7
      // понесут в них параметры, и потерять их здесь значило бы потерять
      // молча.
      expect(
        deepLinkLocation(Uri.parse('qfl://matches/884?from=push#goal')),
        '/matches/884?from=push#goal',
      );
    });

    test('внутренний адрес не подменяется', () {
      // Иначе `redirect` возвращал бы новый адрес на каждый вызов и роутер
      // ушёл бы в цикл перенаправлений.
      expect(deepLinkLocation(Uri.parse('/leagues/join/ABC123')), isNull);
      expect(deepLinkLocation(Uri.parse('/fantasy')), isNull);
    });

    test('ссылка без пути ни на что не указывает', () {
      // `qfl://` открывает приложение, но экрана не называет — стартовый
      // экран решает `initialLocation`, а не эта функция.
      expect(deepLinkLocation(Uri.parse('qfl://')), isNull);
    });

    test('новый диплинк не требует правок разбора', () {
      // Требование недели 6 к неделе 7 (§10): разбор общий, а не частный
      // случай под лигу. Ни `matches`, ни `teams` в этом файле не упомянуты,
      // и всё равно доходят до своих роутов.
      expect(deepLinkLocation(Uri.parse('qfl://teams/92')), '/teams/92');
      expect(deepLinkLocation(Uri.parse('qfl://players/7')), '/players/7');
    });
  });

  test('дефолтная база ссылки-приглашения ведёт на роут вступления', () {
    // Страховка от расхождения: начало ссылки — сборочная константа, а путь
    // `leagues/join` объявлен в роутере отдельно, и переименование роута
    // сломало бы приглашение молча. Здесь это падает тестом.
    const code = 'ABC123';
    expect(
      deepLinkLocation(Uri.parse('${AppConfig.inviteLinkBase}$code')),
      '/leagues/join/$code',
    );
  });
}
