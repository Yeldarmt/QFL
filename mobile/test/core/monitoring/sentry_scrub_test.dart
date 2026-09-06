import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/monitoring/app_sentry.dart';
import 'package:qfl/core/monitoring/sentry_scrub.dart';
import 'package:sentry_flutter/sentry_flutter.dart';

/// Политика персональных данных Sentry — та же, что на бэкенде.
///
/// Проверяется не «маскируется ли что-нибудь», а два конкретных обещания §7:
/// телефон и код входа не уезжают за пределы РК, а машинные коды отказа при
/// этом остаются — без них Sentry превращается в список «что-то упало».
void main() {
  test('телефон маскируется по корню, а не по точному имени', () {
    // На этом бэкендовый модуль однажды прокололся: точный список содержал
    // `phone`, а параметр называется `raw_phone`.
    expect(isSecretKey('phone'), isTrue);
    expect(isSecretKey('raw_phone'), isTrue);
    expect(isSecretKey('phone_number'), isTrue);
    expect(isSecretKey('Phone'), isTrue);
  });

  test('токены маскируются во всех написаниях', () {
    const keys = ['token', 'access_token', 'push_token', 'Authorization'];
    for (final key in keys) {
      expect(isSecretKey(key), isTrue, reason: key);
    }
    expect(isSecretKey('access'), isTrue);
    expect(isSecretKey('refresh'), isTrue);
  });

  test('машинные коды отказа остаются читаемыми', () {
    // `code` корнем съел бы их все, и Sentry потерял бы самое полезное.
    for (final key in ['status_code', 'error_code', 'country_code']) {
      expect(isSecretKey(key), isFalse, reason: key);
    }
    // Ценой того, что одноразовый код входа и машинный код зовутся одинаково:
    // различить их по имени нечем, поэтому маскируется и второй.
    expect(isSecretKey('code'), isTrue);
  });

  test('чистка идёт вглубь — по вложенным картам и спискам', () {
    final scrubbed = scrubSecrets({
      'request': {
        'phone': '+7 777 000 00 00',
        'code': '1234',
        'status_code': 400,
      },
      'events': [
        {'access_token': 'a1', 'round': 3},
      ],
    });

    expect(scrubbed, {
      'request': {
        'phone': secretMask,
        'code': secretMask,
        'status_code': 400,
      },
      'events': [
        {'access_token': secretMask, 'round': 3},
      ],
    });
  });

  test('телефон и токен не уезжают ни телом запроса, ни крошкой', () {
    // Проверяется само событие, а не только функция чистки: `beforeSend`
    // получает `SentryEvent`, у которого `request.data` доступна лишь на
    // чтение, — то есть чистка обязана пересобрать запрос, а не «поправить
    // поле», и ошибка здесь выглядела бы как молчаливая утечка.
    final event = SentryEvent(
      request: SentryRequest(
        url: 'https://qfl.kz/api/v1/auth/phone/verify/',
        method: 'POST',
        queryString: 'phone=%2B77770000000',
        headers: {'Authorization': 'Bearer a1', 'Accept-Language': 'kk'},
        data: {'phone': '+7 777 000 00 00', 'code': '1234'},
      ),
      breadcrumbs: [
        Breadcrumb(
          message: 'POST /auth/phone/verify/',
          data: {'push_token': 'fcm-1', 'status_code': 400},
        ),
      ],
    );

    final scrubbed = scrubEvent(event);

    final request = scrubbed.request!;
    expect(request.data, {'phone': secretMask, 'code': secretMask});
    expect(request.headers['Authorization'], secretMask);
    // Не секретное остаётся читаемым — иначе событие теряет смысл.
    expect(request.headers['Accept-Language'], 'kk');
    expect(request.queryString, secretMask);
    expect(request.url, 'https://qfl.kz/api/v1/auth/phone/verify/');
    expect(scrubbed.breadcrumbs!.single.data, {
      'push_token': secretMask,
      'status_code': 400,
    });
  });

  test('набор правил не разошёлся с бэкендом', () {
    // Общего места у Python и Dart нет, и разойтись они могут только молча.
    // Тест читает сам модуль бэкенда: списки там объявлены буквально, и
    // добавленное в одном месте обязано появиться в другом.
    final source = File('../backend/config/sentry.py').readAsStringSync();

    for (final part in secretKeyParts) {
      expect(source, contains('"$part"'), reason: 'корень «$part»');
    }
    for (final key in secretKeys) {
      expect(source, contains('"$key"'), reason: 'имя «$key»');
    }
  });
}
