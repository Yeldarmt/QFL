import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/l10n/app_language.dart';
import 'package:qfl/core/settings/push_preferences.dart';

/// Устройство на бэкенде: регистрация токена и отвязка от аккаунта (§2.4).
class DeviceRegistry {
  /// Создаёт репозиторий.
  const DeviceRegistry({required this._api});

  final QflApi _api;

  /// Регистрирует или обновляет устройство и возвращает его состояние.
  ///
  /// Один и тот же запрос уходит при каждом старте: эндпоинт идемпотентен по
  /// `push_token` (`apps/devices/services.py::register_device`), и приложение
  /// не обязано помнить, регистрировало ли оно этот токен раньше.
  ///
  /// Ответ не выбрасывается, а возвращается: он и есть источник истины для
  /// экрана настроек — шесть тумблеров приезжают в нём полным набором, даже
  /// если в базе лежит частичная карта (`serializers.py::to_representation`).
  Future<Device> register(DeviceRegistration body) =>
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

/// Собирает тело регистрации устройства из [preferences].
///
/// **Почему настройки идут в КАЖДОЙ регистрации, а не только при их правке.**
/// Сгенерированный клиент кладёт в тело ВСЕ поля модели: `includeIfNull` у
/// `json_serializable` включён по умолчанию (`device_registration.g.dart`), и
/// выразить «этого поля я не присылаю» этим клиентом нечем. Та же грабля
/// описана у `PatchedMe` (`features/profile/data/profile_repository.dart`).
/// Значит регистрация без настроек слала бы пустые `quiet_hours_*` и
/// `favorite_team`, а `services.py:81` пишет присланное как есть — то есть
/// первый же старт приложения стирал бы тихие часы и клуб гостя. Поэтому
/// источник тела — локальное зеркало, которое само наполняется из ответа
/// бэкенда (`pushPreferencesFrom`).
///
/// `push_settings` при этом уходит картой, а не `null`: `DictField` без
/// `allow_null` ответил бы на `null` кодом 400, то есть регистрация перестала
/// бы работать вовсе. Пустая карта сливается с сохранённым и ничего не меняет
/// (`services.py:82-86`).
DeviceRegistration deviceRegistration({
  required String pushToken,
  required PlatformEnum platform,
  required AppLanguage language,
  required String appVersion,
  required PushPreferences preferences,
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
  quietHoursStart: preferences.quietStartMinutes == null
      ? null
      : apiTimeFromMinutes(preferences.quietStartMinutes!),
  quietHoursEnd: preferences.quietEndMinutes == null
      ? null
      : apiTimeFromMinutes(preferences.quietEndMinutes!),
  pushSettings: preferences.categories,
  favoriteTeam: preferences.favoriteTeam,
);

/// Читает состояние устройства с бэкенда в зеркало настроек.
///
/// Ответ главнее локального зеркала: тумблер, выключенный со второго телефона
/// того же человека, иначе так и остался бы здесь включённым.
PushPreferences pushPreferencesFrom(Device device) => PushPreferences(
  categories: device.pushSettings ?? const {},
  quietStartMinutes: minutesFromApiTime(device.quietHoursStart),
  quietEndMinutes: minutesFromApiTime(device.quietHoursEnd),
  favoriteTeam: device.favoriteTeam,
);
