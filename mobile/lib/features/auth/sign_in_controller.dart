import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/features/auth/apple_auth.dart';
import 'package:qfl/features/auth/telegram_auth.dart';
import 'package:qfl/features/profile/profile_providers.dart';

/// Сколько цифр в коде подтверждения.
///
/// Столько шлёт бэкенд: `randbelow(1_000_000):06d` в `apps/accounts/codes.py`.
/// Число здесь одно на весь клиент — длина поля ввода и длина, на которую
/// поле само себя обрезает, обязаны совпадать, иначе последняя цифра кода
/// вводится в никуда.
///
/// Поле обрезает ввод по этой длине, но кнопка «войти» ждёт **непустое** поле,
/// а не ровно шесть цифр: фиксированный код `QFL_SMS_TEST_CODES` (вход для
/// ревью App Store) может быть короче, и клиент, требующий шесть, отрезал бы
/// его вместе с ревью.
const smsCodeLength = 6;

/// Пауза перед повторной отправкой кода, когда сервер своей не назвал.
///
/// Ставка бэкенда — три кода на номер в час (`QFL_SMS_PER_PHONE_HOUR`), и
/// кнопка без паузы тратит её за минуту: человек, у которого SMS идёт
/// медленно, нажимает «ещё раз» трижды и остаётся без входа на час, заплатив
/// за три сообщения (§6.3). Минута — примерно столько идёт SMS у операторов
/// РК, то есть пауза кончается тогда, когда повтор впервые осмыслен.
const _resendPause = Duration(seconds: 60);

/// Шаг входа: номер или код.
enum SignInStage {
  /// Ввод номера телефона.
  phone,

  /// Ввод кода, пришедшего в SMS.
  code,
}

/// Сторонний вход, у которого есть свой нативный SDK.
enum ExternalSignIn {
  /// Sign in with Apple, только iOS.
  apple,

  /// Telegram Login, платформы называет сервер.
  telegram,
}

/// Состояние экрана входа.
class SignInState {
  /// Создаёт состояние входа.
  const SignInState({
    this.stage = SignInStage.phone,
    this.phone = '',
    this.isBusy = false,
    this.failure,
    this.externalFailed,
    this.resendAvailableAt,
  });

  /// Текущий шаг.
  final SignInStage stage;

  /// Номер **как его ввёл пользователь**, без приведения к канону.
  ///
  /// Канон знает бэкенд (`apps/accounts/phone.py`), и клиент его не считает:
  /// вторая, более грубая проверка формата отказывала бы живому абоненту
  /// нового операторского кода. Пользователю этот же текст и показывается на
  /// шаге кода — канонический вид сервер намеренно не возвращает (202 без
  /// тела), чтобы ответ не подтверждал существование номера.
  final String phone;

  /// Запрос в полёте: кнопки заняты, повторное нажатие не уходит вторым SMS.
  final bool isBusy;

  /// Чем закончилась последняя попытка; `null` — ошибки нет.
  final ApiException? failure;

  /// Какой сторонний вход сорвался на стороне SDK, не дойдя до нашего API;
  /// `null` — такого отказа нет.
  ///
  /// Своим полем, а не подделкой [ApiException]: до сервера запрос в этом
  /// случае не дошёл вовсе, и складывать сюда придуманный отказ бэкенда
  /// значило бы врать разбору инцидентов. Отмена человеком сюда НЕ попадает —
  /// показывать по ней нечего.
  final ExternalSignIn? externalFailed;

  /// Когда повторная отправка снова разрешена; `null` — разрешена сейчас.
  final DateTime? resendAvailableAt;

  /// Состояние с заменёнными полями.
  ///
  /// [failure] снимается флагом [clearFailure], а не значением `null`: у
  /// `copyWith` с необязательным параметром «не передавали» и «передали null»
  /// — одно и то же, и снять показанную ошибку было бы нечем.
  ///
  /// [resendAvailableAt] снять нельзя вовсе, и это намеренно: пауза повтора
  /// принадлежит номеру на стороне сервера, а не экрану, и следующий отказ —
  /// скажем, опечатка в номере — не должен её обнулять.
  SignInState copyWith({
    SignInStage? stage,
    String? phone,
    bool? isBusy,
    ApiException? failure,
    bool clearFailure = false,
    ExternalSignIn? externalFailed,
    DateTime? resendAvailableAt,
  }) => SignInState(
    stage: stage ?? this.stage,
    phone: phone ?? this.phone,
    isBusy: isBusy ?? this.isBusy,
    failure: clearFailure ? null : (failure ?? this.failure),
    externalFailed: clearFailure
        ? null
        : (externalFailed ?? this.externalFailed),
    resendAvailableAt: resendAvailableAt ?? this.resendAvailableAt,
  );
}

/// Вход по номеру телефона: запрос кода, повтор, проверка кода.
///
/// `autoDispose`, а не постоянный: экран входа открывается поверх таба и
/// закрывается сразу после входа. Пережившее закрытие состояние означало бы,
/// что вернувшийся пользователь видит шаг ввода кода от прошлой попытки —
/// с кодом, который к этому времени уже истёк (300 с на бэкенде).
final NotifierProvider<SignInController, SignInState> signInProvider =
    NotifierProvider.autoDispose(SignInController.new);

/// Шаги входа. Логика здесь, а не в виджете (§11).
class SignInController extends Notifier<SignInState> {
  @override
  SignInState build() => const SignInState();

  /// Запросить код на введённый номер и перейти к его вводу.
  Future<void> requestCode(String phone) async {
    state = state.copyWith(phone: phone);
    final sent = await _sendCode(phone);
    if (sent && ref.mounted) state = state.copyWith(stage: SignInStage.code);
  }

  /// Выслать код ещё раз на тот же номер.
  Future<void> resendCode() => _sendCode(state.phone);

  /// Вернуться к вводу номера.
  ///
  /// Пауза повтора при этом НЕ снимается: она принадлежит номеру на стороне
  /// сервера, а не экрану, и обнулять её значило бы обещать отправку, которую
  /// бэкенд не выполнит.
  void changePhone() => state = state.copyWith(
    stage: SignInStage.phone,
    clearFailure: true,
  );

  /// Проверить код и войти. `true` — вход состоялся, экран можно закрывать.
  Future<bool> submitCode(String code) async {
    if (state.isBusy) return false;
    state = state.copyWith(isBusy: true, clearFailure: true);

    try {
      final pair = await callApi(
        () => ref
            .read(apiProvider)
            .v1
            .v1AuthPhoneVerifyCreate(
              body: PhoneCodeVerify(phone: state.phone, code: code),
            ),
      );
      await _openSession(pair);
      return true;
    } on ApiException catch (error) {
      if (ref.mounted) {
        state = state.copyWith(isBusy: false, failure: error);
      }
      return false;
    }
  }

  /// Войти через Telegram. `true` — вход состоялся, экран можно закрывать.
  ///
  /// Отмена человеком возвращает `false` молча: он сам закрыл окно Telegram, и
  /// сообщать ему об этом нечего. Дальше всё как у кода из SMS — токен уходит
  /// на бэкенд, тот проверяет подпись публичными ключами Telegram и отвечает
  /// той же парой токенов; ни один из входов не знает про другие.
  Future<bool> signInWithTelegram() async {
    final clientId = ref.read(configProvider).value?.value.telegramClientId;
    // Кнопка без Client ID не показывается вовсе
    // (`telegramSignInAvailableProvider`), так что сюда мы попасть не должны;
    // проверка стоит на случай, если конфиг протух между показом и нажатием.
    if (clientId == null || clientId.isEmpty) return false;

    return _signInExternally(
      ExternalSignIn.telegram,
      token: () => ref.read(telegramAuthProvider).idToken(clientId: clientId),
      exchange: (idToken) => ref
          .read(apiProvider)
          .v1
          .v1AuthTelegramCreate(
            body: TelegramSignIn(idToken: idToken),
          ),
    );
  }

  /// Войти через Apple. `true` — вход состоялся, экран можно закрывать.
  ///
  /// Тот же путь, что у Telegram: отмена — молча, identity-токен — на бэкенд,
  /// который сверяет подпись с ключами Apple и ищет аккаунт по `sub`.
  Future<bool> signInWithApple() => _signInExternally(
    ExternalSignIn.apple,
    token: ref.read(appleAuthProvider).identityToken,
    exchange: (identityToken) => ref
        .read(apiProvider)
        .v1
        .v1AuthAppleCreate(
          body: AppleSignIn(identityToken: identityToken),
        ),
  );

  /// Общий ход стороннего входа: токен от SDK → обмен на бэкенде → сессия.
  Future<bool> _signInExternally(
    ExternalSignIn method, {
    required Future<String?> Function() token,
    required Future<TokenPair> Function(String token) exchange,
  }) async {
    if (state.isBusy) return false;
    state = state.copyWith(isBusy: true, clearFailure: true);
    try {
      final external = await token();
      if (external == null) {
        if (ref.mounted) state = state.copyWith(isBusy: false);
        return false;
      }

      final pair = await callApi(() => exchange(external));
      await _openSession(pair);
      return true;
    } on ApiException catch (error) {
      if (ref.mounted) {
        state = state.copyWith(isBusy: false, failure: error);
      }
      return false;
    } on TelegramSignInFailed {
      return _externalFailed(method);
    } on AppleSignInFailed {
      return _externalFailed(method);
    }
  }

  /// Отказ SDK стороннего входа.
  ///
  /// Причина (сеть, отказ сервиса, сбой SDK) пользователю не показывается: ему
  /// от всех них нужно одно — повторить или войти по номеру. В мониторинг она
  /// тоже не уезжает — отправкой ПЕРЕХВАЧЕННЫХ исключений приложение не
  /// занимается нигде, и заводить этот механизм ради двух кнопок этапы не
  /// стали. Если отказы окажутся частыми, это отдельная задача.
  bool _externalFailed(ExternalSignIn method) {
    if (ref.mounted) {
      state = state.copyWith(isBusy: false, externalFailed: method);
    }
    return false;
  }

  /// Открыть сессию по выданной паре токенов — общий хвост всех входов.
  Future<void> _openSession(TokenPair pair) async {
    // Сессия открывается до снятия `isBusy`: экран закрывается сразу за этим,
    // и лишний кадр «кнопка снова активна» пользователю не нужен.
    await ref.read(sessionProvider.notifier).signIn(pair);
    // Клуб, выбранный до входа, переезжает в профиль — но экран его не ждёт:
    // это второй запрос после и без того долгого входа, а его отказ ничего не
    // отменяет (`MeController.adoptDeviceClub`).
    unawaited(ref.read(meProvider.notifier).adoptDeviceClub());
  }

  /// Отправка кода: общая часть первого запроса и повтора.
  ///
  /// Возвращает `true`, если бэкенд принял запрос (202 без тела).
  Future<bool> _sendCode(String phone) async {
    if (state.isBusy) return false;
    state = state.copyWith(isBusy: true, clearFailure: true);

    try {
      await callApi(
        () => ref
            .read(apiProvider)
            .v1
            .v1AuthPhoneRequestCodeCreate(
              body: PhoneCodeRequest(phone: phone),
            ),
      );
      if (ref.mounted) {
        state = state.copyWith(
          isBusy: false,
          resendAvailableAt: _now().add(_resendPause),
        );
      }
      return true;
    } on ApiException catch (error) {
      if (ref.mounted) {
        state = state.copyWith(
          isBusy: false,
          failure: error,
          resendAvailableAt: _pauseAfter(error),
        );
      }
      return false;
    }
  }

  /// До какого момента блокировать повтор после отказа.
  ///
  /// `null` — не блокировать.
  ///
  /// Пауза ставится только там, где сервер уже посчитал попытку: исчерпанная
  /// ставка (429 с `Retry-After`) и исчерпанная квота номера. Неразобранный
  /// номер и обрыв связи её не ставят — там повтор нужен немедленно, и
  /// шестьдесят секунд ожидания были бы наказанием за опечатку.
  DateTime? _pauseAfter(ApiException error) {
    if (error is! ApiDomainError) return null;
    if (error.retryAfter case final wait?) return _now().add(wait);
    // Квоту номера сервер отдаёт без `Retry-After` — окно она считает своё
    // (час и сутки), и точного времени назвать не может. Своя пауза здесь не
    // обещание успеха, а защита от очереди бесполезных запросов.
    return error.code == 'sms_quota_exceeded' ? _now().add(_resendPause) : null;
  }

  DateTime _now() => ref.read(clockProvider)();
}
