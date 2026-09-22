import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/api/qfl_api.dart';
import 'package:qfl/core/api/api_client.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:qfl/features/fantasy/round_points_providers.dart';
import 'package:qfl/features/leagues/leagues_providers.dart';

import 'package:shared_preferences/shared_preferences.dart';

import '../../support/fake_backend.dart';

/// Что личные данные не переживают выход из аккаунта.
///
/// Отдельным файлом, а не по одному тесту в каждой фиче, потому что правило
/// одно на все такие провайдеры и нарушается оно по одной причине: `.family`
/// в Riverpod по умолчанию keep-alive, то есть значение живёт и после того,
/// как экран закрыт. Ключ семейства при этом от пользователя не зависит — у
/// своей команды это `team: null` у всех, — и следующий вошедший получил бы из
/// кеша ЧУЖИЕ данные.
///
/// Найдено security-review всей ветки: правило было записано в докстроке
/// `myTeamProvider`, три провайдера ему следовали, а два семейства этапов 6 и
/// 7 — нет.
void main() {
  /// Контейнер поверх хранилища с сохранённым входом и ОТВЕЧАЮЩИМ бэкендом.
  ///
  /// Бэкенд подменяется отвечающим, а не выключенным, и это не удобство:
  /// без данных провайдеры ушли бы в `AsyncError` сами, и проверка «после
  /// выхода данных нет» проходила бы независимо от починки — то есть не
  /// проверяла бы ничего. Проверено: с выключенной сетью тест зелёный и на
  /// нечиненом коде.
  Future<ProviderContainer> signedIn() async {
    FlutterSecureStorage.setMockInitialValues({
      'auth.access': 'a1',
      'auth.refresh': 'r1',
    });
    final tokens = await TokenStore.open();
    // Настройки подменяются, потому что от них зависит язык, а язык
    // спрашивает интерсептор на КАЖДОМ запросе: без подмены
    // `settingsStoreProvider` бросает и запрос падает как «сети нет».
    SharedPreferences.setMockInitialValues({'settings.language': 'kk'});
    final settings = SettingsStore(await SharedPreferences.getInstance());
    final backend = FakeBackend({
      _standingsPath: _standingsPage,
      _pointsPath: _pointsBody,
    });
    final container = ProviderContainer(
      overrides: [
        tokenStoreProvider.overrideWithValue(tokens),
        settingsStoreProvider.overrideWithValue(settings),
        apiProvider.overrideWith(
          (ref) => QflApi(
            createDio(
              currentLanguage: () => ref.read(languageProvider),
              tokens: ref.read(tokenStoreProvider),
              onSessionExpired: () =>
                  ref.read(sessionProvider.notifier).expire(),
            )..httpClientAdapter = backend,
          ),
        ),
      ],
    );
    addTearDown(container.dispose);
    return container;
  }

  /// Есть ли у провайдера данные.
  bool hasData(AsyncValue<Object?> value) =>
      value is AsyncData && value.value != null;

  test('таблица лиги не доживает до выхода из аккаунта', () async {
    final container = await signedIn();
    container.listen(leagueTableProvider(1), (_, _) {}, fireImmediately: true);
    await container.read(leagueTableProvider(1).future);

    // Предусловие, без которого тест был бы вакуумным: данные РЕАЛЬНО есть,
    // и дальше проверяется их исчезновение, а не их отсутствие с самого начала.
    expect(
      hasData(container.read(leagueTableProvider(1))),
      isTrue,
      reason: 'предусловие: до выхода таблица загружена',
    );

    await container.read(sessionProvider.notifier).signOut();

    // Состав участников мини-лиги виден только её участникам, поэтому таблица
    // обязана исчезнуть вместе с сессией, а не дожить в keep-alive-семействе.
    expect(hasData(container.read(leagueTableProvider(1))), isFalse);
  });

  test('вход другим номером не получает прежнюю расшифровку очков', () async {
    final container = await signedIn();
    const query = (round: 25, team: null);

    container.listen(
      roundPointsProvider(query),
      (_, _) {},
      fireImmediately: true,
    );
    await container.read(roundPointsProvider(query).future);
    expect(
      hasData(container.read(roundPointsProvider(query))),
      isTrue,
      reason: 'предусловие: до выхода расшифровка загружена',
    );

    await container.read(sessionProvider.notifier).signOut();
    await container
        .read(sessionProvider.notifier)
        .signIn(const TokenPair(access: 'a2', refresh: 'r2'));

    // Ключ семейства у своей команды один и тот же у всех (`team: null`),
    // поэтому именно здесь чужая расшифровка и всплыла бы у нового вошедшего.
    expect(hasData(container.read(roundPointsProvider(query))), isFalse);
  });
}

const _standingsPath = '/api/v1/fantasy/leagues/1/standings/';
const _pointsPath = '/api/v1/fantasy/rounds/25/points/';

/// Страница таблицы лиги: смещение, а не курсор (§4.4).
const Map<String, Object?> _standingsPage = {
  'count': 1,
  'results': [
    {
      'team': {
        'id': 7,
        'name': 'Команда 7',
        'emblem_symbol': 'shield',
        'emblem_color': 'gold',
      },
      'place': 1,
      'place_change': null,
      'round_points': 10,
      'total': 40,
    },
  ],
  'next': null,
  'previous': null,
};

/// Расшифровка очков одного тура — минимальная форма, какую принимает модель
/// контракта. Содержимое неважно: тест проверяет наличие данных, а не их вид.
const Map<String, Object?> _pointsBody = {
  'round': {
    'id': 78,
    'round': 25,
    'deadline_at': '2026-09-08T12:00:00.000Z',
    'status': 'final',
    'fixtures': <Map<String, Object?>>[],
  },
  'team': {
    'id': 7,
    'name': 'Менің командам',
    'emblem_symbol': 'shield',
    'emblem_color': 'gold',
  },
  'squad': {'rows': <Object?>[], 'is_inherited': false},
  'entries': <Object?>[],
  'matches': <Object?>[],
  'chip': null,
  'points': 20,
  'transfer_cost': 0,
  'adjustment': null,
  'total': 20,
  'rank': 1,
  'reckoning': null,
};
