import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/settings/settings_providers.dart';

/// Настройки, которые клиент обязан спросить у бэкенда, а не зашивать у себя:
/// текущий сезон и тур, зоны таблицы, минимальная версия, таймзона.
///
/// Старт приложения этим запросом **не гейтится**: экраны открываются сразу и
/// живут на дефолтах, пока ответ не пришёл. Иначе первый запуск при слабой
/// сети (§3.4) упирался бы в спиннер вместо интерфейса.
final configProvider = FutureProvider<Config>(
  (ref) async {
    // Часть полей ответа локализована (название турнира, названия зон),
    // поэтому смена языка обязана перезапросить конфиг, а не оставить прежний.
    ref.watch(languageProvider);
    final api = ref.watch(apiProvider);
    return callApi(api.v1.v1ConfigRetrieve);
  },
  retry: retryNetworkFailures,
);
