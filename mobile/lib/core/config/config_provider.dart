import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/cache/cache_first_load.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/settings/settings_providers.dart';

/// Настройки, которые клиент обязан спросить у бэкенда, а не зашивать у себя:
/// текущий сезон и тур, зоны таблицы, минимальная версия, таймзона.
///
/// Старт приложения этим запросом **не гейтится**: экраны открываются сразу и
/// живут на дефолтах, пока ответ не пришёл. Иначе первый запуск при слабой
/// сети (§3.4) упирался бы в спиннер вместо интерфейса.
final configProvider =
    AsyncNotifierProvider<ConfigController, Cached<Config>>(
  ConfigController.new,
  retry: retryNetworkFailures,
);

/// Загрузка `/config/`: сначала сохранённый ответ, следом сеть.
///
/// Конфиг кешируется наравне со справочными экранами, и это не «на всякий
/// случай»: цвета и подписи зон турнирной таблицы живут только здесь
/// (§2.2), и без кеша офлайн-таблица теряла бы зоны — найдено живым прогоном
/// с остановленным бэкендом на этапе 5. Возраст конфига пользователю не
/// показывается: плашка «данные от HH:MM» относится к самим данным экрана.
class ConfigController extends AsyncNotifier<Cached<Config>>
    with CacheFirstLoad<Config> {
  @override
  Future<Cached<Config>> build() {
    // Часть полей ответа локализована (название турнира, названия зон),
    // поэтому смена языка обязана перезапросить конфиг, а не оставить прежний.
    // По той же причине язык входит в ключ кеша.
    _key = 'config|lang=${ref.watch(languageProvider).code}';
    return loadCacheFirst();
  }

  late String _key;

  @override
  Future<Cached<Config>?> readCache() =>
      ref.read(responseCacheProvider).read(_key, _decode);

  @override
  Future<Cached<Config>> fetch() async {
    final config = await callApi(ref.read(apiProvider).v1.v1ConfigRetrieve);
    final fetchedAt = DateTime.now();
    await ref
        .read(responseCacheProvider)
        .write(_key, config.toJson(), fetchedAt);
    return Cached(value: config, fetchedAt: fetchedAt, isStale: false);
  }

  static Config _decode(Object? json) =>
      Config.fromJson(json! as Map<String, Object?>);
}

/// Показывать ли логотипы клубов.
///
/// Флаг — рубильник перед публикацией в сторах (§5.2): бэкенд при выключенном
/// флаге не отдаёт ссылку вовсе, но клиент не должен зависеть от того, что
/// сервер уже обновлён. Конфиг не доехал — логотипов нет, монограмма
/// показывается сразу, а не после ответа (старт экранами конфига не гейтится).
///
/// Живёт рядом с конфигом, а не в справочнике клубов: это поле `/config/`, и
/// спрашивают о нём все экраны, где вообще появляется клуб, — от таблицы до
/// прайс-листа фэнтези.
final clubLogosEnabledProvider = Provider<bool>(
  (ref) => ref.watch(configProvider).value?.value.clubLogosEnabled ?? false,
);

/// Показывать ли фотографии игроков.
///
/// Рубильник того же рода, что [clubLogosEnabledProvider], и спрашивается у
/// сервера по той же причине: показ чужих портретов — предмет договорённости с
/// КФФ и открытый правовой вопрос §12, а выключать его надо будет настройкой
/// деплоя, без релиза. Бэкенд при выключенном флаге не отдаёт ссылок вовсе, но
/// клиент на это не полагается. Конфиг не доехал — фотографий нет, силуэт
/// показывается сразу, а не после ответа.
final playerPhotosEnabledProvider = Provider<bool>(
  (ref) => ref.watch(configProvider).value?.value.playerPhotosEnabled ?? false,
);
