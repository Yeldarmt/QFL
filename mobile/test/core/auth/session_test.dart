import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/analytics/analytics.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/settings/settings_store.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/fake_analytics.dart';

void main() {
  /// Контейнер провайдеров поверх хранилища с заданным содержимым.
  Future<(ProviderContainer, TokenStore)> sessionWith(
    TokenPair? saved, {
    FakeAnalytics? analytics,
    SettingsStore? settings,
  }) async {
    FlutterSecureStorage.setMockInitialValues({
      if (saved != null) 'auth.access': saved.access,
      if (saved != null) 'auth.refresh': saved.refresh,
    });
    SharedPreferences.setMockInitialValues({});
    final tokens = await TokenStore.open();
    // Настройки подменяются даже там, где тест их не проверяет: вход отмечает
    // в них отправленную регистрацию (§9), и без подмены провайдер отвечал бы
    // тем же `StateError`, что и в `main()`.
    final store =
        settings ?? SettingsStore(await SharedPreferences.getInstance());
    final container = ProviderContainer(
      overrides: [
        tokenStoreProvider.overrideWithValue(tokens),
        settingsStoreProvider.overrideWithValue(store),
        analyticsProvider.overrideWithValue(
          analytics ?? const SilentAnalytics(),
        ),
      ],
    );
    addTearDown(container.dispose);
    return (container, tokens);
  }

  test('сохранённая пара — это вход', () async {
    final (container, _) =
        await sessionWith(const TokenPair(access: 'a1', refresh: 'r1'));

    expect(container.read(sessionProvider), isTrue);
  });

  test('пустое хранилище — входа нет', () async {
    final (container, _) = await sessionWith(null);

    expect(container.read(sessionProvider), isFalse);
  });

  test('вход сохраняет пару целиком и открывает разделы', () async {
    final (container, tokens) = await sessionWith(null);

    await container
        .read(sessionProvider.notifier)
        .signIn(const TokenPair(access: 'a2', refresh: 'r2'));

    expect(container.read(sessionProvider), isTrue);
    // Обе части, а не только `access`: обновление на бэкенде идёт с ротацией,
    // и пара без `refresh` однажды отправила бы человека на повторный вход по
    // SMS, а это прямые деньги (§6.3).
    expect(tokens.current?.access, 'a2');
    expect(tokens.current?.refresh, 'r2');
    // И в самом хранилище, а не только в памяти: следующий запуск должен
    // найти вход на месте.
    expect(
      await const FlutterSecureStorage().readAll(),
      {'auth.access': 'a2', 'auth.refresh': 'r2'},
    );
  });

  test('первый вход — это регистрация, второй уже нет', () async {
    // §9 считает воронку по установкам, а отличить регистрацию от повторного
    // входа контракту нечем: `POST /auth/phone/verify/` отвечает парой токенов
    // и молчит о том, завёл ли он аккаунт. Мерка — «первый вход на этом
    // устройстве», и держится она в настройках, а не в памяти провайдера:
    // иначе перезапуск приложения давал бы вторую регистрацию.
    SharedPreferences.setMockInitialValues({});
    final settings = SettingsStore(await SharedPreferences.getInstance());
    final analytics = FakeAnalytics();
    final (container, _) =
        await sessionWith(null, analytics: analytics, settings: settings);
    final session = container.read(sessionProvider.notifier);

    await session.signIn(const TokenPair(access: 'a1', refresh: 'r1'));
    await session.signOut();
    await session.signIn(const TokenPair(access: 'a2', refresh: 'r2'));

    expect(analytics.countOf('registration_completed'), 1);
    expect(settings.registrationReported, isTrue);
  });

  test('выход стирает пару и снимает вход', () async {
    final (container, tokens) =
        await sessionWith(const TokenPair(access: 'a1', refresh: 'r1'));

    await container.read(sessionProvider.notifier).signOut();

    expect(container.read(sessionProvider), isFalse);
    // Не только состояние в памяти: следующий запуск не должен найти пару.
    expect(tokens.hasSession, isFalse);
    expect(await const FlutterSecureStorage().readAll(), isEmpty);
  });

  test('отвергнутое обновление снимает вход', () async {
    // Так интерсептор сообщает экранам, что пара больше не действует;
    // токены к этому моменту он уже стёр сам.
    final (container, _) =
        await sessionWith(const TokenPair(access: 'a1', refresh: 'r1'));

    container.read(sessionProvider.notifier).expire();

    expect(container.read(sessionProvider), isFalse);
  });
}
