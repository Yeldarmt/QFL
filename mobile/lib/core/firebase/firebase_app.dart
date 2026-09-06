import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/foundation.dart' show kIsWeb;

/// Поднят ли Firebase — один раз на всё приложение.
///
/// Общий на пуши и на аналитику: `Firebase.initializeApp()` в двух местах
/// значил бы две попытки поднять один и тот же SDK и два разных ответа на
/// вопрос «а он вообще поднялся». Ответ здесь один и запоминается.
Future<bool> ensureFirebaseApp() => _app ??= _initialize();

Future<bool>? _app;

Future<bool> _initialize() async {
  // В браузере Firebase не поднимаем вовсе, и это не осторожность.
  // `Firebase.initializeApp()` без опций на web падает на
  // `assert(options != null)` (`firebase_core_web/src/firebase_core_web.dart`),
  // а `AssertionError` — это `Error`, и раньше он уходил наружу мимо
  // `on Exception`: красная ошибка на каждом старте web-сборки, найденная
  // `devtools-verify` этапа 6. Пушей в web у приложения нет (VAPID-ключа и
  // service worker'а проект не заводил), аналитике web-сборка тоже не нужна —
  // она не выпускается.
  if (kIsWeb) return false;

  try {
    await Firebase.initializeApp();
    return true;
  } on Object {
    // Конфигурации проекта в сборке нет: `google-services.json` и
    // `GoogleService-Info.plist` держит владелец проекта, а не репозиторий
    // (§11, R8). Приложение продолжает работать без пушей и без аналитики —
    // падение здесь означало бы, что CI и любая сборка со стороны не
    // запускаются вовсе. `on Object`, а не `on Exception`: платформенный слой
    // отвечает и `Error`'ами, чему пример — web выше.
    return false;
  }
}
