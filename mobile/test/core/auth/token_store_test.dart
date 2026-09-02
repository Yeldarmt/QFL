import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/auth/token_store.dart';

void main() {
  const storage = FlutterSecureStorage();

  /// Заводит хранилище с заданным содержимым.
  Future<TokenStore> openWith(Map<String, String> values) {
    FlutterSecureStorage.setMockInitialValues(values);
    return TokenStore.open();
  }

  test('пустое хранилище входом не считается', () async {
    final store = await openWith({});

    expect(store.hasSession, isFalse);
    expect(store.current, isNull);
  });

  test('сохранённая пара переживает переоткрытие хранилища', () async {
    final store = await openWith({});
    await store.save(const TokenPair(access: 'a1', refresh: 'r1'));

    // Именно переоткрытие, а не чтение того же экземпляра: у него пара лежит
    // в памяти, и такая проверка прошла бы, даже если бы запись не дошла до
    // платформы. Здесь же это следующий запуск приложения.
    final reopened = await TokenStore.open();

    expect(reopened.current?.access, 'a1');
    expect(reopened.current?.refresh, 'r1');
  });

  test('половина пары входом не считается', () async {
    // `access` живёт тридцать минут, и без `refresh` восстановить его нечем.
    // Показать аккаунт, который отвалится на первом же запросе, хуже, чем
    // сразу предложить войти.
    final store = await openWith({'auth.access': 'a1'});

    expect(store.hasSession, isFalse);
  });

  test('выход стирает оба ключа, а не только тот, что читают', () async {
    final store = await openWith({});
    await store.save(const TokenPair(access: 'a1', refresh: 'r1'));

    await store.clear();

    expect(store.hasSession, isFalse);
    // Забытый в хранилище `refresh` — это девяносто дней действующего доступа
    // к аккаунту на устройстве, с которого пользователь вышел.
    expect(await storage.readAll(), isEmpty);
  });

  test('обновление пары перезаписывает и refresh тоже', () async {
    // Ротация включена: каждый вызов `auth/refresh/` выдаёт новую пару, и
    // сохранение только `access` однажды оставило бы клиент с мёртвым
    // `refresh` и повторным входом по SMS.
    final store = await openWith({});
    await store.save(const TokenPair(access: 'a1', refresh: 'r1'));

    await store.save(const TokenPair(access: 'a2', refresh: 'r2'));
    final reopened = await TokenStore.open();

    expect(reopened.current?.access, 'a2');
    expect(reopened.current?.refresh, 'r2');
  });
}
