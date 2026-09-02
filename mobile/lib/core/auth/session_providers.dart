import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/models/token_pair.dart';
import 'package:qfl/core/auth/token_store.dart';

/// Хранилище токенов.
///
/// Значения нет до старта: защищённое хранилище открывается асинхронно, и
/// провайдер переопределяется в `main` готовым экземпляром — тем же приёмом,
/// что и настройки. Так экраны узнают о наличии аккаунта синхронно, и таб
/// фэнтези не мигает приглашением войти тому, кто уже вошёл.
final tokenStoreProvider = Provider<TokenStore>(
  (ref) => throw StateError(
    'tokenStoreProvider переопределяется в main() (lib/main.dart)',
  ),
);

/// Есть ли у пользователя аккаунт.
///
/// Наружу отдаётся факт входа, а не токены: экранам они не нужны, а модель
/// `TokenPair` печатает оба поля своим `toString()` и в дереве виджетов
/// оказалась бы в дампах ошибок Flutter.
final sessionProvider = NotifierProvider<SessionController, bool>(
  SessionController.new,
);

/// Состояние входа и выход из аккаунта.
class SessionController extends Notifier<bool> {
  @override
  bool build() => ref.read(tokenStoreProvider).hasSession;

  /// Вход: пара сохраняется, фэнтези и лиги открываются.
  ///
  /// Запись в хранилище и состояние экранов меняются здесь вместе, а не по
  /// отдельности: сохранённая пара без снятого требования аккаунта означала бы
  /// вошедшего пользователя, которому таб всё ещё предлагает войти.
  Future<void> signIn(TokenPair pair) async {
    await ref.read(tokenStoreProvider).save(pair);
    state = true;
  }

  /// Выход: пара стирается, фэнтези и лиги снова просят войти.
  ///
  /// Кнопка появится в профиле на этапе 3. Локальный выход — единственный,
  /// который вообще возможен: чёрного списка токенов на бэкенде нет осознанно
  /// (`QFL-W5/checks/stage-3-security-review.md`), и «выйти со всех устройств»
  /// потребовало бы отдельной работы на стороне сервера.
  Future<void> signOut() async {
    await ref.read(tokenStoreProvider).clear();
    state = false;
  }

  /// Обновление отвергнуто бэкендом — вход больше не действует.
  ///
  /// Токены к этому моменту уже стёрты интерсептором; здесь остаётся только
  /// сообщить экранам, что аккаунта нет.
  void expire() => state = false;
}
