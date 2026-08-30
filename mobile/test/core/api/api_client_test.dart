import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/l10n/app_language.dart';

import '../../support/recording_adapter.dart';

void main() {
  late RecordingAdapter adapter;

  setUp(() {
    adapter = RecordingAdapter();
  });

  Dio dioWith({AppLanguage Function()? currentLanguage}) =>
      createDio(baseUrl: 'http://test.local', currentLanguage: currentLanguage)
        ..httpClientAdapter = adapter;

  test('запрос уходит с Accept-Language текущего языка', () async {
    await dioWith(currentLanguage: () => AppLanguage.kk).get<void>('/ping');

    expect(adapter.lastRequest.headers['Accept-Language'], 'kk');
  });

  test('смена языка подхватывается без пересоздания клиента', () async {
    // Переключатель языка (этап 3) меняет язык на лету: если бы интерцептор
    // читал язык один раз при сборке Dio, следующий запрос ушёл бы со старым.
    var language = AppLanguage.kk;
    final dio = dioWith(currentLanguage: () => language);

    await dio.get<void>('/ping');
    language = AppLanguage.ru;
    await dio.get<void>('/ping');

    expect(adapter.requests.first.headers['Accept-Language'], 'kk');
    expect(adapter.requests.last.headers['Accept-Language'], 'ru');
  });

  test('без явного языка запрос уходит на казахском, а не на языке системы',
      () async {
    // §2.3: казахский по умолчанию. Русская локаль устройства не должна
    // молча превращать приложение в русское — это решает пользователь
    // переключателем языка (этап 3).
    await dioWith().get<void>('/ping');

    expect(adapter.lastRequest.headers['Accept-Language'], 'kk');
  });

  test('запрашивается JSON, а не HTML-страница DRF', () async {
    await dioWith().get<void>('/ping');

    expect(adapter.lastRequest.headers['Accept'], 'application/json');
  });

  test('таймауты проставлены', () async {
    final dio = dioWith();

    expect(dio.options.connectTimeout, AppConfig.connectTimeout);
    expect(dio.options.receiveTimeout, AppConfig.receiveTimeout);
  });

  test('базовый адрес по умолчанию — локальный бэкенд', () {
    // Прод-адрес в сборку не зашит: релиз обязан передать его --dart-define.
    expect(AppConfig.apiBaseUrl, 'http://localhost:8000');
  });

  test('createApiClient отдаёт клиент версии v1', () {
    final api = createApiClient(
      baseUrl: 'http://test.local',
      currentLanguage: () => AppLanguage.en,
    );

    expect(api.v1, isA<V1Client>());
    // Версия зашита генератором из info.version схемы: клиент собран из неё,
    // а не написан руками.
    expect(QflApi.version, '1.0.0');
  });
}
