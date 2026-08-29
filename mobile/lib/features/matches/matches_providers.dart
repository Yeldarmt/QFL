import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/cache/cache_providers.dart';
import 'package:qfl/core/cache/cached.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/settings/settings_providers.dart';
import 'package:qfl/features/matches/data/live_polling.dart';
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

/// Порядок «сначала кеш, потом сеть» (§3.4).
///
/// Вынесен в примесь, а не написан дважды: туры и матчи тура грузятся
/// одинаково, и разъехавшиеся копии этой логики означали бы, что плашка
/// возраста данных на одном экране есть, а на другом нет.
mixin CacheFirstLoad<T> on AsyncNotifier<Cached<T>> {
  /// Читает сохранённый ответ; `null` — в кеше пусто.
  Future<Cached<T>?> readCache();

  /// Ходит в сеть и обновляет кеш.
  Future<Cached<T>> fetch();

  /// Первое состояние экрана.
  Future<Cached<T>> loadCacheFirst() async {
    final cached = await readCache();
    if (cached == null) {
      // Показывать нечего — ждём сеть. Её отказ станет состоянием «нет
      // данных» с повтором, а не пустым списком.
      return fetch();
    }

    // Кеш уже можно рисовать, поэтому сеть догоняет в фоне: на медленной
    // сети (§3.4) экран открывается сразу, а не после ответа.
    unawaited(refresh());
    return cached;
  }

  /// Перечитывает данные из сети.
  ///
  /// Сеть молчит — на экране остаётся кеш с плашкой «данные от HH:MM»:
  /// подменять показанные данные экраном ошибки §3.4 запрещает.
  Future<void> refresh() async {
    try {
      final fresh = await fetch();
      // Экран мог закрыться, пока шёл запрос: запись в состояние
      // уничтоженного провайдера — это исключение на ровном месте.
      if (ref.mounted) state = AsyncData(fresh);
    } on ApiException {
      // Молча: возраст показанных данных уже виден в плашке.
    }
  }
}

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
  return ref.watch(configProvider).value?.currentRound ??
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
