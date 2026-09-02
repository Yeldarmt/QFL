import 'package:flutter/services.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:qfl/api/models/token_pair.dart';

/// Пара JWT в защищённом хранилище платформы: Keychain и Android Keystore.
///
/// Отдельно от `SettingsStore`: тот — обёртка над `SharedPreferences`, а те не
/// шифруются. `refresh` живёт девяносто дней (`config/settings/base.py`), и
/// открытым текстом — в бэкапе Android или в песочнице iOS — ему не место.
///
/// Пара держится ещё и в памяти ([current]): интерсептор спрашивает её на
/// каждом запросе, а платформенный канал в горячем пути — это лишние
/// миллисекунды на каждой картинке списка матчей.
class TokenStore {
  TokenStore._(this._storage, this._current);

  /// Открывает хранилище, прочитав сохранённую пару.
  ///
  /// Вызывается до первого кадра: экран должен сразу знать, есть аккаунт или
  /// нет, иначе таб фэнтези мигнёт приглашением войти уже вошедшему.
  static Future<TokenStore> open([
    FlutterSecureStorage storage = const FlutterSecureStorage(
      // Дефолт пакета — `unlocked`: после перезагрузки телефона до первого
      // разблокирования Keychain не отдаст токены, и запуск по пушу (неделя 7)
      // увидел бы аккаунт потерянным. `first_unlock` этого избегает,
      // `_this_device` не пускает пару в бэкап: восстановленный на чужом
      // устройстве JWT — это молча переданная сессия.
      iOptions: IOSOptions(
        accessibility: KeychainAccessibility.first_unlock_this_device,
      ),
    ),
  ]) async => TokenStore._(storage, await _read(storage));

  static const _accessKey = 'auth.access';
  static const _refreshKey = 'auth.refresh';

  final FlutterSecureStorage _storage;

  TokenPair? _current;

  /// Пара текущего входа; `null` — аккаунта нет.
  ///
  /// Наружу отдаётся модель, у которой `toString()` от freezed печатает оба
  /// токена целиком. В `debugPrint`, в логи и в крэш-репорты она попадать не
  /// должна — предупреждение security-review недели 5.
  TokenPair? get current => _current;

  /// Есть ли сохранённый вход.
  bool get hasSession => _current != null;

  /// Сохраняет пару целиком.
  ///
  /// Именно целиком: обновление токенов на бэкенде идёт с ротацией — каждый
  /// вызов `auth/refresh/` выдаёт новый `refresh` вместе с `access`. Записать
  /// только `access` значит однажды остаться без обновления и отправить
  /// пользователя на повторный вход по SMS, а это прямые деньги (§6.3).
  Future<void> save(TokenPair pair) async {
    _current = pair;
    await _storage.write(key: _accessKey, value: pair.access);
    await _storage.write(key: _refreshKey, value: pair.refresh);
  }

  /// Стирает пару — выход из аккаунта и отвергнутое обновление.
  ///
  /// Отказ платформы проглатывается НАМЕРЕННО, и только здесь: выход обязан
  /// состояться, даже если Keychain или Keystore ответили ошибкой. Пара уже
  /// снята из памяти строкой выше, то есть приложение аккаунта больше не
  /// видит; исключение отсюда наружу отменило бы выход целиком, и сессия
  /// вернулась бы при следующем запуске — после того, как человек явно
  /// попросил выйти. Найдено security-review всей ветки.
  Future<void> clear() async {
    _current = null;
    // Каждая половина стирается своей попыткой, а не обе одной: упавшее
    // удаление `access` иначе не дало бы даже начать удаление `refresh`, и на
    // диске остались бы ОБЕ — то есть `_read` при следующем запуске увидел бы
    // целую пару и вернул сессию. Половина пары входом не считается.
    await _delete(_accessKey);
    await _delete(_refreshKey);
  }

  /// Стирает один ключ, не давая отказу платформы отменить выход.
  Future<void> _delete(String key) async {
    try {
      await _storage.delete(key: key);
    } on PlatformException catch (_) {
      // Молча: аккаунта приложение уже не видит (`_current` снят), а
      // проброшенное исключение отменило бы выход целиком — после того, как
      // человек явно попросил выйти.
    }
  }

  static Future<TokenPair?> _read(FlutterSecureStorage storage) async {
    try {
      final access = await storage.read(key: _accessKey);
      final refresh = await storage.read(key: _refreshKey);
      // Половина пары — не вход: `access` без `refresh` протухнет через
      // полчаса, и восстановить его будет нечем. Показать аккаунт, который
      // отвалится на первом же запросе, хуже, чем сразу предложить войти.
      if (access == null || refresh == null) return null;
      return TokenPair(access: access, refresh: refresh);
    } on PlatformException {
      // Хранилище недоступно: заблокированная связка ключей, сломанный
      // Keystore после смены отпечатка, отключённые пользователем данные
      // сайта на web. Приложение при этом обязано открыться — справочная
      // часть по §4.5 живёт без аккаунта, — поэтому запуск не падает, а
      // считается запуском без входа.
      return null;
    }
  }
}
