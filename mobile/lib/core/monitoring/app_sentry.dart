import 'dart:async';

import 'package:qfl/core/monitoring/sentry_scrub.dart';
import 'package:sentry_flutter/sentry_flutter.dart';

/// Адрес проекта Sentry. Задаётся сборкой: `--dart-define=SENTRY_DSN=...`.
const _dsn = String.fromEnvironment('SENTRY_DSN');

/// Имя окружения в интерфейсе Sentry — отдельной настройкой, а не производным
/// от режима сборки: стенд и бой обязаны различаться в списке событий.
const _environment = String.fromEnvironment(
  'SENTRY_ENVIRONMENT',
  defaultValue: 'local',
);

/// Поднимает Sentry и запускает приложение через [appRunner] (§7).
///
/// Пустой DSN — не авария и не повод не запуститься: боевого проекта Sentry у
/// задачи ещё нет (§12 — заказчик), а деплой идёт на неделе 8. Тогда
/// приложение просто стартует без мониторинга — ровно так же тихо, как это
/// делает бэкенд (`backend/config/sentry.py`).
Future<void> runWithSentry(FutureOr<void> Function() appRunner) async {
  if (_dsn.isEmpty) {
    await appRunner();
    return;
  }

  await SentryFlutter.init(
    (options) {
      options
        ..dsn = _dsn
        ..environment = _environment
        // Ни IP, ни имени пользователя, ни тел запросов. Выписано явно, хотя
        // это и умолчание SDK: смена умолчания в мажорной версии открыла бы
        // дыру молча, а строка в коде — ещё и место, где написано, почему так.
        ..sendDefaultPii = false
        // Снимок экрана — то, чего у бэкенда нет вовсе и что в мобильном SDK
        // выключается сознательно: авария на шаге ввода кода приложила бы к
        // событию картинку с номером телефона и одноразовым кодом, и никакая
        // чистка полей её бы не поймала. Дерево виджетов
        // (`attachViewHierarchy`) выключено умолчанием SDK и здесь не
        // выписано только потому, что поле помечено экспериментальным, —
        // включать его нельзя ни при каком случае по той же причине.
        ..attachScreenshot = false
        // Трассировка — это деньги и объём, а нужна она не с первого дня.
        // Аварии приходят независимо от неё (то же значение на бэкенде).
        ..tracesSampleRate = 0
        // Скобки не украшение: без них каскад `..beforeBreadcrumb` цеплялся
        // бы к телу лямбды, а не к настройкам.
        ..beforeSend = ((event, hint) => scrubEvent(event))
        ..beforeBreadcrumb = ((crumb, hint) => _scrubCrumb(crumb));
    },
    appRunner: appRunner,
  );
}

/// Вычищает из события то, что в него могло попасть от нас.
///
/// Публична ради теста: поднять настоящий клиент Sentry в тесте нельзя, а
/// проверять политику персональных данных по докстроке — то же самое, что не
/// проверять её вовсе.
///
/// Локальных переменных кадра — второй дыры бэкендового модуля — во Flutter
/// нет: Dart их в трейсбек не кладёт, поэтому одноразовый код входа из
/// `submitCode(code)` сюда не попадает в принципе.
SentryEvent scrubEvent(SentryEvent event) {
  final request = event.request;
  if (request != null) {
    // Запрос пересобирается, а не правится по полям: `data` у него доступна
    // только на чтение, а `copyWith` объявлен устаревшим — присвоение целиком
    // остаётся единственным путём, которым SDK разрешает его изменить.
    event.request = SentryRequest(
      url: request.url,
      method: request.method,
      // Строка запроса приезжает целиком и разбору по ключам не поддаётся —
      // проще снять её всю, чем гадать, что в ней.
      queryString: request.queryString == null ? null : secretMask,
      fragment: request.fragment,
      apiTarget: request.apiTarget,
      data: scrubSecrets(request.data),
      headers: _scrubStrings(request.headers),
      env: request.env,
      // Cookies не переносятся вовсе: `Authorization` у нас живёт заголовком,
      // но чужая интеграция может положить сессию и сюда.
    );
  }

  event.breadcrumbs = event.breadcrumbs?.map(_scrubCrumb).nonNulls.toList();
  return event;
}

/// Чистит данные крошки.
///
/// Сообщение крошки не трогается и не отбрасывается — в отличие от бэкенда,
/// где консольный поставщик SMS печатал в лог номер и код разом
/// (`SECRET_LOGGER_PREFIXES`). В приложении такого логгера нет: свободный
/// текст сюда кладут интеграции SDK — навигация и запросы, — и секрет у них
/// живёт в `data`, разбираемой по ключам.
Breadcrumb? _scrubCrumb(Breadcrumb? crumb) {
  final data = crumb?.data;
  if (crumb == null || data == null) return crumb;

  // Карта пересобирается поэлементно, а не приводится к типу: `scrubSecrets`
  // работает с `Object?` и отдаёт `Map<Object?, Object?>`, который крошке не
  // подходит, — приведение падало бы на КАЖДОЙ крошке с данными, то есть
  // тихо ломало бы отправку событий целиком (поймано тестом).
  crumb.data = {
    for (final entry in data.entries)
      entry.key: isSecretKey(entry.key)
          ? secretMask
          : scrubSecrets(entry.value),
  };
  return crumb;
}

Map<String, String>? _scrubStrings(Map<String, String>? values) {
  if (values == null) return null;

  return values.map(
    (key, value) => MapEntry(key, isSecretKey(key) ? secretMask : value),
  );
}
