import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/cache/cache_first_load.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/core/time/live_polling.dart';
import 'package:qfl/features/matches/data/matches_repository.dart';

/// Репозиторий матчей.
///
/// Пересоздаётся при смене языка: он входит в ключи кеша, потому что названия
/// клубов бэкенд отдаёт локализованными.
final matchesRepositoryProvider = Provider<MatchesRepository>(
  (ref) => MatchesRepository(
    api: ref.watch(apiProvider),
    cache: ref.watch(responseCacheProvider),
    languageCode: ref.watch(languageProvider).code,
  ),
);

/// Туры сезона (§2.1).
final roundsProvider =
    AsyncNotifierProvider<RoundsController, Cached<List<Round>>>(
  RoundsController.new,
  retry: noAutomaticRetry,
);

/// Загрузка списка туров.
class RoundsController extends AsyncNotifier<Cached<List<Round>>>
    with CacheFirstLoad<List<Round>> {
  late MatchesRepository _repository;

  @override
  Future<Cached<List<Round>>> build() {
    _repository = ref.watch(matchesRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<List<Round>>?> readCache() => _repository.cachedRounds();

  @override
  Future<Cached<List<Round>>> fetch() => _repository.fetchRounds();
}

/// Тур, выбранный пользователем; `null` — «какой скажет бэкенд».
final selectedRoundProvider = NotifierProvider<SelectedRoundController, int?>(
  SelectedRoundController.new,
);

/// Выбор тура в ленте.
class SelectedRoundController extends Notifier<int?> {
  @override
  int? build() => null;

  /// Переключает тур.
  ///
  /// Повторный выбор того же тура состояние не трогает: иначе тап по уже
  /// выбранному чипу пересобирал бы список матчей на ровном месте.
  void select(int round) {
    if (state == round) return;
    state = round;
  }
}

/// Тур, который показывает экран, или `null`, если календаря нет вовсе.
final visibleRoundProvider = Provider<int?>((ref) {
  final selected = ref.watch(selectedRoundProvider);
  if (selected != null) return selected;

  final rounds = ref.watch(roundsProvider).value?.value ?? const <Round>[];
  // Текущий тур определяет бэкенд — у него окно в три дня вокруг первых
  // матчей тура (`apps/matches/services.CURRENT_ROUND_WINDOW`). Клиент,
  // берущий «первый по номеру», показывал бы март в августе.
  final current = rounds.where((round) => round.isCurrent).firstOrNull;
  if (current != null) return current.round;

  // Запасные источники: тот же признак из `/config/` (его считает тот же
  // сервис), затем последний тур календаря — сезон мог закончиться, и
  // текущего тура уже нет ни у одного из них.
  return ref.watch(configProvider).value?.value.currentRound ??
      rounds.lastOrNull?.round;
});

/// Матчи показанного тура.
final roundMatchesProvider =
    AsyncNotifierProvider<RoundMatchesController, Cached<List<MatchList>>>(
  RoundMatchesController.new,
  retry: noAutomaticRetry,
);

/// Загрузка матчей тура.
class RoundMatchesController extends AsyncNotifier<Cached<List<MatchList>>>
    with CacheFirstLoad<List<MatchList>> {
  late MatchesRepository _repository;
  late int _round;

  @override
  Future<Cached<List<MatchList>>> build() {
    _repository = ref.watch(matchesRepositoryProvider);
    final round = ref.watch(visibleRoundProvider);
    if (round == null) {
      // Календарь пуст: экран рисует «расписание не опубликовано» сам и этот
      // провайдер не читает. Тихо вернуть пустой список нельзя — он выглядел
      // бы как пустой тур.
      throw StateError('Матчи тура читаются только при выбранном туре');
    }
    _round = round;
    return loadCacheFirst();
  }

  @override
  Future<Cached<List<MatchList>>?> readCache() =>
      _repository.cachedRoundMatches(_round);

  @override
  Future<Cached<List<MatchList>>> fetch() =>
      _repository.fetchRoundMatches(_round);
}

/// Матч целиком: таймлайн, составы и факты (§2.1).
// Тип семейства (`AsyncNotifierProviderFamily`) из `flutter_riverpod` не
// экспортируется, поэтому написать его слева нельзя — параметры заданы справа.
// ignore: specify_nonobvious_property_types
final matchProvider =
    AsyncNotifierProvider.family<MatchController, Cached<MatchDetail>, int>(
  MatchController.new,
  retry: noAutomaticRetry,
);

/// Загрузка матча.
class MatchController extends AsyncNotifier<Cached<MatchDetail>>
    with CacheFirstLoad<MatchDetail> {
  /// Создаёт загрузку матча [matchId].
  MatchController(this.matchId);

  /// Матч, который грузит этот экземпляр.
  final int matchId;

  late MatchesRepository _repository;

  @override
  Future<Cached<MatchDetail>> build() {
    _repository = ref.watch(matchesRepositoryProvider);
    return loadCacheFirst();
  }

  @override
  Future<Cached<MatchDetail>?> readCache() => _repository.cachedMatch(matchId);

  @override
  Future<Cached<MatchDetail>> fetch() => _repository.fetchMatch(matchId);

  /// Повторный вход на экран, когда загрузка уже жива (keep-alive).
  ///
  /// Незавершённый матч загружается заново — с тем же ожиданием сети, что и
  /// первый вход: переход из пуша почти всегда повторный, и показ данных из
  /// памяти сразу оставлял на экране составы часовой давности (сухой прогон 2,
  /// п. 10). Сыгранный матч остаётся на экране, сеть догоняет в фоне.
  void reopen() {
    final shown = state.value;
    if (shown != null && patienceFor(shown.value) != null) {
      ref.invalidateSelf();
    } else {
      unawaited(refresh());
    }
  }

  /// Незавершённый матч ждёт сеть, завершённый открывается из кеша сразу.
  ///
  /// У незавершённого кеш стареет за минуты: составы объявляют за час до
  /// старта, счёт меняется по ходу. Показанный мгновенно, он сменялся свежими
  /// данными на глазах, а при неудачном запросе так и оставался старым до
  /// свайпа (сухой прогон 2, п. 10). У сыгранного счёт уже не изменится.
  @override
  NetworkPatience? patienceFor(MatchDetail value) => switch (value.status) {
    StatusEnum.finished || StatusEnum.technicalDefeat => null,
    _ => matchNetworkPatience,
  };
}

/// Ожидание сети экраном матча (решение kickoff этапа 6a).
const matchNetworkPatience = NetworkPatience(
  grace: Duration(milliseconds: 700),
  retries: 3,
  retryDelay: Duration(seconds: 5),
);

/// Живое обновление открытого матча: перезапрос раз в 30 секунд (§2.1).
///
/// Перечитывается весь матч, а не счёт из `/matches/live/`, и это решение
/// kickoff этапа 7: живой список отдаёт `MatchList` без событий, и гол
/// появлялся бы в шапке, но не в ленте прямо под ней. Цена измерена — 17 КБ
/// на запрос против 2 КБ.
///
/// Опрос заводится, только пока матч идёт: у сыгранного матча счёт больше не
/// меняется, и опрашивать его — трата батареи и трафика на неизменный ответ.
/// `isAutoDispose` и есть механизм «пока экран открыт»: без подписчика
/// провайдер уничтожается, а с ним и тикер.
// ignore: specify_nonobvious_property_types
final liveMatchProvider = Provider.family<void, int>(
  (ref, matchId) {
    final isLive = ref.watch(
      matchProvider(matchId).select(
        (match) => match.value?.value.isLive ?? false,
      ),
    );
    if (!isLive) return;

    final ticker = LiveRefreshTicker();
    final subscription = ticker.ticks.listen((_) {
      unawaited(ref.read(matchProvider(matchId).notifier).refresh());
    });
    ref.onDispose(() {
      unawaited(subscription.cancel());
      ticker.dispose();
    });
  },
  isAutoDispose: true,
);

/// Идущие матчи: опрос раз в 30 секунд, пока экран виден (§2.1).
///
/// `isAutoDispose` здесь и есть механизм «пока экран виден»: экран
/// подписывается на провайдер, только когда его вкладка активна
/// (`TickerMode`), а без подписчиков Riverpod уничтожает провайдер — и тикер
/// вместе с ним.
final liveMatchesProvider = StreamProvider<List<MatchList>>(
  (ref) {
    final repository = ref.watch(matchesRepositoryProvider);
    final ticker = LiveRefreshTicker();
    ref.onDispose(ticker.dispose);
    return pollLiveMatches(fetch: repository.liveMatches, ticks: ticker.ticks);
  },
  isAutoDispose: true,
);
