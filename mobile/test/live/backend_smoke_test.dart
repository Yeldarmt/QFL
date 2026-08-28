@Tags(['live'])
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/l10n/app_language.dart';

/// Проверка сгенерированного клиента против живого бэкенда.
///
/// Пропускается по умолчанию (`dart_test.yaml`): нужен поднятый `make up`.
/// Запуск: `flutter test --run-skipped -t live`.
///
/// Юнит-тесты на фикстурах ловят разъезд моделей со схемой, но не ловят разъезд
/// схемы с тем, что бэкенд отдаёт по сети, — на этапе 1 именно живая проверка
/// нашла затёртый заголовок `Vary`, которого не увидел ни один тест.
void main() {
  test('/api/v1/config/ отвечает и разбирается в типизированную модель', () async {
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    final config = await callApi(() => api.v1.v1ConfigRetrieve());

    expect(config.languages, contains('kk'));
    expect(config.defaultLanguage, 'kk');
    expect(config.timezone, 'Asia/Almaty');
  });

  test('Accept-Language действительно меняет язык названий', () async {
    // Заголовок проставляется интерцептором, но проверить, что бэкенд его
    // слушает, можно только на живом ответе.
    final kk = await callApi(
      () => createApiClient(currentLanguage: () => AppLanguage.kk)
          .v1
          .v1ConfigRetrieve(),
    );
    final en = await callApi(
      () => createApiClient(currentLanguage: () => AppLanguage.en)
          .v1
          .v1ConfigRetrieve(),
    );

    expect(kk.tournament?.name, kk.tournament?.nameKk);
    expect(en.tournament?.name, en.tournament?.nameEn);
    expect(kk.tournament?.name, isNot(en.tournament?.name));
  });

  test('список матчей дочитывается до конца без исключения', () async {
    final api = createApiClient(currentLanguage: () => AppLanguage.kk);

    var page = await callApi(() => api.v1.v1MatchesList());
    var pages = 1;
    while (page.next != null && pages < 50) {
      final cursor = Uri.parse(page.next!).queryParameters['cursor'];
      page = await callApi(() => api.v1.v1MatchesList(cursor: cursor));
      pages++;
    }

    // Дочитали до страницы, у которой next == null: именно этот случай ломался
    // до правки контракта на этапе 1.
    expect(page.next, isNull);
    expect(pages, greaterThan(1));
  });
}
