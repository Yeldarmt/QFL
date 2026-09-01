import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/auth/session_providers.dart';

/// Мой профиль с бэкенда; `null` — аккаунта нет.
///
/// Наличие входа проверяется здесь, а не на экране: `/api/v1/me/` — путь из
/// списка защищённых, и без аккаунта запрос по нему вернул бы `401`, то есть
/// гость видел бы в профиле ошибку вместо ровно того же профиля без блока
/// аккаунта. Заодно `watch` на сессии делает провайдер зависимым от неё:
/// вход перезапрашивает профиль, выход обнуляет его без отдельного вызова.
///
/// Ответ **не кешируется**. `CacheFirstLoad` держит правило §3.4 для
/// справочных данных, а здесь единственное, что показывается, — телефон, и
/// пользователю он известен лучше, чем нам. Класть его в общую базу кеша
/// рядом с матчами значило бы завести персональные данные там, где их до сих
/// пор не было, и заново решать, чем их чистить на выходе из аккаунта.
final meProvider = FutureProvider<Me?>(
  (ref) async {
    if (!ref.watch(sessionProvider)) return null;
    return callApi(ref.read(apiProvider).v1.v1MeRetrieve);
  },
  retry: retryNetworkFailures,
);
