import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/l10n/app_language.dart';

/// Устройство на бэкенде: регистрация токена и отвязка от аккаунта (§2.4).
class DeviceRegistry {
  /// Создаёт репозиторий.
  const DeviceRegistry({required this._api});

  final QflApi _api;

  /// Регистрирует или обновляет устройство.
  ///
  /// Один и тот же запрос уходит при каждом старте: эндпоинт идемпотентен по
  /// `push_token` (`apps/devices/services.py::register_device`), и приложение
  /// не обязано помнить, регистрировало ли оно этот токен раньше.
  Future<void> register(DeviceRegistration body) =>
      callApi(() => _api.v1.v1DevicesCreate(body: body));

  /// Снимает с устройства аккаунт при выходе (§4.5).
  ///
  /// Устройство остаётся активным: гол любимого клуба, старт матча и
  /// объявленные составы приходят и без аккаунта — гаснут только адресные
  /// пуши, которые после выхода некому адресовать.
  Future<void> detach(String pushToken) => callApi(
    () => _api.v1.v1DevicesDetachCreate(
      body: DeviceToken(pushToken: pushToken),
    ),
  );
}

/// Собирает тело регистрации устройства.
///
/// **Про `push_settings: {}` и незаполненные поля.** Сгенерированный клиент
/// кладёт в тело ВСЕ поля модели, включая незаданные — `includeIfNull` у
/// `json_serializable` включён по умолчанию (`device_registration.g.dart`), и
/// выразить «этого поля я не присылаю» этим клиентом нечем. Та же грабля
/// описана у `PatchedMe` (`features/profile/data/profile_repository.dart`).
/// Отсюда два следствия, о которых обязан знать этап 7:
///
/// * `push_settings` уходит пустой картой, а НЕ `null`: `DictField` без
///   `allow_null` ответил бы на `null` кодом 400, то есть регистрация
///   перестала бы работать вовсе. Пустая карта сливается с сохранёнными
///   тумблерами и ничего не меняет (`services.py:82-86`);
/// * `quiet_hours_*` и `favorite_team` уходят пустыми и ЗАТИРАЮТ сохранённое
///   (`services.py:80` пишет присланное как есть). Сегодня затирать нечего —
///   поставить эти поля можно только с экрана настроек этапа 7. Как только
///   экран появится, тело регистрации обязано собираться из локального
///   зеркала настроек, которое этот же этап и заводит; иначе первый запуск
///   после правки сотрёт тихие часы и клуб гостя.
DeviceRegistration deviceRegistration({
  required String pushToken,
  required PlatformEnum platform,
  required AppLanguage language,
  required String appVersion,
  String? timezone,
}) => DeviceRegistration(
  pushToken: pushToken,
  platform: platform,
  appVersion: appVersion,
  // Язык устройства, а не пользователя: у одного человека два телефона с
  // разными языками, и пуш идёт на языке того, который его получает
  // (решение 4 kickoff этапа 2).
  language: LanguageEnum.fromJson(language.code),
  timezone: timezone,
  pushSettings: const {},
);
