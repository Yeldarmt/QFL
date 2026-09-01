import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';

void main() {
  /// Контейнер провайдеров поверх хранилища с заданным содержимым.
  Future<(ProviderContainer, TokenStore)> sessionWith(TokenPair? saved) async {
    FlutterSecureStorage.setMockInitialValues({
      if (saved != null) 'auth.access': saved.access,
      if (saved != null) 'auth.refresh': saved.refresh,
    });
    final tokens = await TokenStore.open();
    final container = ProviderContainer(
      overrides: [tokenStoreProvider.overrideWithValue(tokens)],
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
