import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:telegram_login/telegram_login.dart';

/// Нативный вход через Telegram, спрятанный за узким интерфейсом.
///
/// Имя не `TelegramSignIn`: так зовётся тело запроса в сгенерированном
/// клиенте (`api/models/telegram_sign_in.dart`), и два одинаковых имени в
/// одном файле контроллера не разошлись бы.
///
/// Интерфейс нужен ровно затем, чтобы контроллер входа не знал про плагин:
/// нативный SDK в виджет-тесте не поднимается, и без подмены единственный
/// способ проверить вход был бы живым запуском на устройстве.
///
/// Наружу отдаётся ID-токен, потому что больше ничего от Telegram нам не
/// нужно: обмен кода авторизации на токен делает сам SDK внутри приложения,
/// а проверяет токен бэкенд по публичным ключам (`apps/accounts/telegram.py`).
// Тип с единственным методом здесь именно тип, как у `Analytics` и
// `PushMessaging`: реализация поднимает нативный SDK, а в тестах её заменяет
// двойник со своим поведением (отмена, отказ, готовый токен), и подменяются
// они провайдером.
// ignore: one_member_abstracts
abstract interface class TelegramAuth {
  /// Провести человека через окно Telegram и вернуть ID-токен.
  ///
  /// `null` — вход отменён самим человеком; это не ошибка и показывать по
  /// этому поводу нечего. Любая другая неудача — [TelegramSignInFailed].
  Future<String?> idToken({required String clientId});
}

/// Вход не состоялся не по воле человека: сеть, SDK или сам Telegram.
///
/// Причина не разбирается на виды: пользователю от «SDK не настроен» и
/// «Telegram ответил пятисоткой» нужно одно и то же — попробовать ещё раз или
/// войти по номеру. Сама причина остаётся в [message] — её читает разработчик
/// на живом прогоне, автоматической отправки перехваченных исключений в
/// приложении нет.
class TelegramSignInFailed implements Exception {
  /// Создаёт отказ с техническим описанием [message].
  const TelegramSignInFailed(this.message);

  /// Что сказал плагин. Пользователю не показывается.
  final String message;

  @override
  String toString() => 'TelegramSignInFailed($message)';
}

/// Вход через официальный SDK Telegram, обёрнутый плагином `telegram_login`.
class PluginTelegramAuth implements TelegramAuth {
  /// Создаёт вход поверх [plugin].
  PluginTelegramAuth({TelegramLogin? plugin})
      : _plugin = plugin ?? TelegramLogin();

  final TelegramLogin _plugin;

  @override
  Future<String?> idToken({required String clientId}) async {
    try {
      await _plugin.configure(
        TelegramLoginConfiguration(
          clientId: clientId,
          redirectUri: AppConfig.telegramRedirectUri,
          // `openid` обязателен и даёт `sub` — ключ аккаунта. `profile` несёт
          // имя, которым заполняется профиль: своего экрана ввода имени у
          // этого входа нет. `phone` — то, чем вход склеивается с аккаунтом,
          // заведённым по SMS (`services.sign_in_with_telegram`); Telegram
          // спрашивает на него отдельное согласие, и отказ законен.
          //
          // `telegram:bot_access` здесь НЕТ намеренно (решение kickoff этапа
          // 6 недели 12): бота у нас нет, пуши идут через FCM, а согласие «на
          // будущее» §11 запрещает.
          scopes: const ['openid', 'profile', 'phone'],
        ),
      );
      final result = await _plugin.login();
      return result.idToken;
    } on TelegramLoginError catch (error) {
      if (error.code == TelegramLoginErrorCode.cancelled) return null;
      throw TelegramSignInFailed('${error.code.name}: ${error.message}');
    }
  }
}

/// Возврат ли это из Telegram после входа, а не адрес экрана.
///
/// Нужен роутеру, и вот почему. Схема возврата — наша же `qfl://`, а Flutter
/// отдаёт роутеру ЛЮБУЮ пришедшую ссылку этой схемы (`onNewIntent` →
/// `pushRouteInformation`). Значит `qfl://telegram-login?code=…` доезжает до
/// `go_router` наравне со ссылкой-приглашением и без этой проверки показал бы
/// экран «адрес не найден» поверх входа — ровно в момент, когда человек
/// вернулся из Telegram. Сам код из ссылки роутеру не нужен: его забирает
/// нативный SDK, которому Android доставляет тот же intent.
bool isTelegramCallback(Uri uri) {
  final redirect = Uri.parse(AppConfig.telegramRedirectUri);
  // Только схема, хост и путь: в запросе приезжают `code` и `state`, и
  // сравнивать ссылку целиком значило бы не узнать её никогда.
  return uri.scheme == redirect.scheme &&
      uri.host == redirect.host &&
      uri.path == redirect.path;
}

/// Вход через Telegram, которым пользуется контроллер экрана входа.
final telegramAuthProvider = Provider<TelegramAuth>(
  (ref) => PluginTelegramAuth(),
);
