import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/deeplinks/deep_link.dart';
import 'package:qfl/core/push/device_registry.dart';
import 'package:qfl/core/push/push_notification.dart';
import 'package:qfl/core/push/push_providers.dart';
import 'package:qfl/core/settings/push_preferences.dart';
import 'package:qfl/core/settings/settings_providers.dart';

/// Состояние пуш-слоя.
enum PushStatus {
  /// Слой ещё не поднимали.
  idle,

  /// Пушей на этой сборке нет: Firebase не сконфигурирован (R8) или платформа
  /// контракту неизвестна (web).
  unavailable,

  /// Человек отказал в разрешении. Устройство не регистрируется вовсе:
  /// `push_token` в контракте обязателен, а взять его неоткуда.
  denied,

  /// Токен получен, устройство зарегистрировано, подписки живут.
  ready,
}

/// Жизненный цикл пушей: разрешение, токен, регистрация устройства, тапы.
///
/// Логика здесь, а не в виджете (§11): виджету остаётся показать SnackBar.
class PushController extends Notifier<PushStatus> {
  final StreamController<PushNotification> _inApp =
      StreamController<PushNotification>.broadcast();
  final StreamController<String> _locations =
      StreamController<String>.broadcast();
  final List<StreamSubscription<void>> _subscriptions = [];
  String? _token;

  @override
  PushStatus build() {
    // Смена языка интерфейса переотправляет устройство: язык пуша — поле
    // `Device.language`, и без этого человек, переключившийся на русский,
    // продолжал бы получать казахские пуши (решение 2 kickoff этапа 6).
    ref.listen(languageProvider, (previous, next) {
      if (previous == next) return;
      unawaited(_register());
    });

    ref.onDispose(() {
      for (final subscription in _subscriptions) {
        unawaited(subscription.cancel());
      }
      unawaited(_inApp.close());
      unawaited(_locations.close());
    });

    return PushStatus.idle;
  }

  /// Пуши, пришедшие в открытое приложение, — их показывает `PushHost`.
  Stream<PushNotification> get inAppPushes => _inApp.stream;

  /// Адреса экранов, на которые ведут открытые пуши.
  ///
  /// Контроллер решает КУДА (разбирает ссылку, отсекает пустую и неразборную),
  /// а переход выполняет `PushHost`. Так пуш-слой не импортирует роутер: иначе
  /// `core/auth` → `core/push` → `core/router` → `core/auth` замыкались бы в
  /// цикл — он ничего не ломает, но связывает три core-модуля без нужды
  /// (находка pro-review этапа 6).
  Stream<String> get openings => _locations.stream;

  /// Поднимает пуш-слой: разрешение, токен, регистрация, подписки.
  ///
  /// Зовётся после первого кадра, а не из `main()`: системный диалог поверх
  /// белого экрана — отказ без контекста (решение 7 kickoff этапа 6).
  Future<void> start() async {
    if (state != PushStatus.idle) return;

    final messaging = ref.read(pushMessagingProvider);
    if (!await messaging.configure()) {
      state = PushStatus.unavailable;
      return;
    }
    if (!await messaging.requestPermission()) {
      state = PushStatus.denied;
      return;
    }

    final token = await messaging.token();
    if (token == null) {
      state = PushStatus.denied;
      return;
    }
    _token = token;

    _subscriptions
      ..add(
        messaging.tokenRefreshes().listen((refreshed) {
          // Токен FCM меняет сам — после переустановки, чистки данных или
          // своего срока. Новый уезжает на бэкенд без перезапуска, иначе
          // пуши перестают доходить молча.
          _token = refreshed;
          unawaited(_register());
        }),
      )
      ..add(messaging.arrivals().listen(_receive))
      ..add(messaging.openings().listen(open));

    // Тап, поднявший приложение из закрытого состояния, лежит и ждёт — это и
    // есть DoD недели: пуш о дедлайне открывает «Мою команду». Разбирается ДО
    // регистрации намеренно: человек уже нажал, и заставлять его ждать сеть
    // (а при её отказе — не открыть экран вовсе) было бы ровно наоборот.
    final launch = await messaging.launchOpening();
    if (launch != null) open(launch);

    await _register();

    state = PushStatus.ready;
  }

  /// Перерегистрирует устройство после входа — теперь оно с аккаунтом.
  Future<void> attachDevice() => _register();

  /// Сохраняет [next] локально и увозит на бэкенд.
  ///
  /// `true` — бэкенд принял. `false` значит одно из двух: сети не было или
  /// устройство не зарегистрировано вовсе (человек отказал в разрешении —
  /// токена нет, слать нечего). Различить их экрану нужно, и различает он их
  /// по [state]: при `denied`/`unavailable` наверху и так висит строка
  /// состояния, и второй жалобой на несохранённость она была бы шумом.
  ///
  /// Локально сохраняется в любом случае: правка, сделанная в самолёте,
  /// обязана дожить до сети, а не исчезнуть вместе со снеком.
  Future<bool> savePreferences(PushPreferences next) async {
    await ref.read(pushPreferencesProvider.notifier).set(next);
    return _register();
  }

  /// Отвязывает устройство от аккаунта перед выходом.
  ///
  /// Зовётся из `SessionController.signOut` ДО стирания пары токенов:
  /// `/devices/detach/` требует аутентификации, и после стирания запрос ушёл
  /// бы без неё.
  Future<void> detachDevice() async {
    final token = _token;
    if (token == null) return;

    try {
      await ref.read(deviceRegistryProvider).detach(token);
    } on ApiException {
      // Выход из аккаунта сети не ждёт. Прежнее объяснение здесь было неверным:
      // оно обещало, что не отвязавшееся устройство «перестанет получать
      // адресные пуши на первой же неудачной отправке», — но FCM-токен жив,
      // отправка проходит успешно, и неудачи не наступает никогда. Устройство
      // молча оставалось за прежним владельцем.
      //
      // Чинит это бэкенд, а не повтор отсюда: вошедший забирает устройство при
      // очередной регистрации токена (`devices/services.py`, `_is_writable_by`).
      // Повторять отвязку из приложения бессмысленно ровно в главном случае —
      // когда телефоном пользуется уже другой человек, а прежнего в этом
      // приложении больше нет.
    }
  }

  /// Открывает экран, на который ведёт [push].
  ///
  /// Разбор один на все ссылки — тот же, что у ссылки-приглашения недели 6
  /// (`deepLinkLocation`). Своей таблицы «событие → экран» у пушей нет: она
  /// разъехалась бы с адресами, которые собирает бэкенд.
  void open(PushNotification push) {
    ref
        .read(analyticsProvider)
        .send(AnalyticsEvent.pushOpened(category: push.category));

    final link = push.link;
    if (link == null) return;

    final uri = Uri.tryParse(link);
    final location = uri == null ? null : deepLinkLocation(uri);
    // Адреса нет или он не разобрался — приложение просто открывается.
    // Адрес, которого нет в роутере, сюда доезжает: его покажет
    // `RouteNotFoundScreen`, а не исключение.
    if (location == null) return;

    _locations.add(location);
  }

  void _receive(PushNotification push) {
    ref
        .read(analyticsProvider)
        .send(AnalyticsEvent.pushReceived(category: push.category));
    _inApp.add(push);
  }

  /// Отправляет устройство на бэкенд. `true` — бэкенд принял.
  Future<bool> _register() async {
    final token = _token;
    if (token == null) return false;

    final environment = ref.read(deviceEnvironmentProvider);
    final platform = environment.platform;
    if (platform == null) return false;

    final sent = ref.read(pushPreferencesProvider);
    try {
      final device = await ref
          .read(deviceRegistryProvider)
          .register(
            deviceRegistration(
              pushToken: token,
              platform: platform,
              language: ref.read(languageProvider),
              appVersion: AppConfig.appVersion,
              preferences: sent,
              timezone: await environment.timezone(),
            ),
          );
      if (!ref.mounted) return true;
      // Ответ забирается в зеркало только если за время запроса человек ничего
      // не переключил: иначе ответ на ПРЕДЫДУЩЕЕ состояние вернул бы тумблер
      // обратно у человека на глазах.
      if (ref.read(pushPreferencesProvider) == sent) {
        await ref
            .read(pushPreferencesProvider.notifier)
            .set(pushPreferencesFrom(device));
      }
      return true;
    } on ApiException {
      // Регистрация не удалась — экраны об этом не узнают: пуши не то, ради
      // чего человек открыл приложение. Повтор придёт сам, следующим стартом
      // или обновлением токена. Экран настроек — исключение: он ждёт ответа
      // и показывает, что изменение не сохранено.
      return false;
    }
  }
}
