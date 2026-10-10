import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/cache/cached.dart';

/// Терпение к сети у экрана, которому кеш устаревает быстро (этап 6a).
///
/// Экран сначала ждёт сеть [grace]: успела — свежие данные без мигания, нет —
/// кеш с плашкой возраста, как обычно (§3.4). Неудачное обновление
/// повторяется [retries] раз через [retryDelay]: брошенный по таймауту запрос
/// в день тура иначе оставлял на экране старые составы до ручного свайпа
/// (сухой прогон 2, п. 10).
class NetworkPatience {
  /// Создаёт правило ожидания.
  const NetworkPatience({
    required this.grace,
    required this.retries,
    required this.retryDelay,
  });

  /// Сколько ждать сеть, прежде чем показать кеш.
  final Duration grace;

  /// Сколько раз повторить неудачное обновление.
  final int retries;

  /// Пауза перед каждым повтором.
  final Duration retryDelay;
}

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

  /// Как ждать сеть, когда на экране [value]; `null` — кеш сразу, без повторов.
  ///
  /// По умолчанию `null`: таблица, каталог и туры меняются редко, и ожидание
  /// сети на них было бы задержкой без пользы.
  NetworkPatience? patienceFor(T value) => null;

  /// Сколько повторов ещё осталось после неудачного обновления.
  int _retriesLeft = 0;

  /// Запланированный повтор; один на экземпляр, чтобы опрос и свайп не
  /// накапливали таймеры поверх друг друга.
  Timer? _retry;

  /// Первое состояние экрана.
  Future<Cached<T>> loadCacheFirst() async {
    final cached = await readCache();
    if (cached == null) {
      // Показывать нечего — ждём сеть. Её отказ станет состоянием «нет
      // данных» с повтором, а не пустым списком.
      return fetch();
    }

    final patience = patienceFor(cached.value);
    if (patience == null) {
      // Кеш уже можно рисовать, поэтому сеть догоняет в фоне: на медленной
      // сети (§3.4) экран открывается сразу, а не после ответа.
      unawaited(refresh());
      return cached;
    }
    return _awaitNetwork(cached, patience);
  }

  /// Ждёт сеть не дольше `grace`, затем отдаёт кеш и догружает в фоне.
  ///
  /// Запрос один: ушедший за `grace` не бросается и не дублируется, его ответ
  /// просто приходит позже и заменяет кеш на экране.
  Future<Cached<T>> _awaitNetwork(
    Cached<T> cached,
    NetworkPatience patience,
  ) async {
    _retriesLeft = patience.retries;
    // Ответ запоминается, а не только факт ответа: пришедший в тот же миг,
    // когда истекло ожидание, успех иначе читался бы отказом.
    var settled = false;
    Cached<T>? answer;
    final network = _fetchOrNull().then((value) {
      settled = true;
      return answer = value;
    });
    final early = await network.timeout(patience.grace, onTimeout: () => null);
    if (early ?? answer case final fresh?) return fresh;

    // Сеть не успела: кеш показывается сразу с плашкой возраста. Без неё
    // экран до ответа (до 10 с таймаута) выдавал бы старые составы за свежие;
    // пришедший ответ плашку снимет.
    final stale = Cached(
      value: cached.value,
      fetchedAt: cached.fetchedAt,
      isStale: true,
    );
    if (settled) {
      // Сеть уже ответила отказом. Повтор планируется здесь, а не через
      // `_adopt`: сборка ещё не вернула значение, и состояние, по которому
      // `_onRefreshFailed` решает про повтор, пока пусто.
      _scheduleRetry(patience);
    } else {
      unawaited(_adopt(network));
    }
    return stale;
  }

  /// Принимает ответ запроса, не успевшего за `grace`.
  Future<void> _adopt(Future<Cached<T>?> network) async {
    final fresh = await network;
    if (!ref.mounted) return;
    if (fresh != null) {
      state = AsyncData(fresh);
    } else {
      _onRefreshFailed();
    }
  }

  /// Запрос в сеть, отказ которого — `null`, а не исключение.
  Future<Cached<T>?> _fetchOrNull() async {
    try {
      return await fetch();
    } on ApiException {
      return null;
    }
  }

  /// Перечитывает данные из сети.
  ///
  /// Сеть молчит — на экране остаются показанные данные, но помеченные
  /// несвежими: §3.4 требует плашку «данные от HH:MM» вместо экрана ошибки,
  /// и без этой пометки экран, открытый до потери сети, продолжал бы молча
  /// показывать устаревающие цифры как свежие (находка devtools-verify на
  /// этапе 5).
  ///
  /// Каждый вызов снаружи (вход на экран, свайп, живой опрос) заново даёт
  /// экрану полный запас повторов; повтор по таймеру запас только тратит.
  Future<void> refresh() {
    final shown = state.value;
    _retriesLeft = shown == null ? 0 : patienceFor(shown.value)?.retries ?? 0;
    return _refresh();
  }

  Future<void> _refresh() async {
    try {
      final fresh = await fetch();
      // Экран мог закрыться, пока шёл запрос: запись в состояние
      // уничтоженного провайдера — это исключение на ровном месте.
      if (ref.mounted) state = AsyncData(fresh);
    } on ApiException {
      // `mounted` проверяется до чтения состояния: у уничтоженного провайдера
      // обращение к `state` само по себе бросает исключение.
      if (!ref.mounted) return;
      _onRefreshFailed();
    }
  }

  /// Помечает показанное несвежим и, если экран терпелив, планирует повтор.
  void _onRefreshFailed() {
    final shown = state.value;
    if (shown == null) return;
    if (!shown.isStale) {
      state = AsyncData(
        Cached(value: shown.value, fetchedAt: shown.fetchedAt, isStale: true),
      );
    }
    final patience = patienceFor(shown.value);
    if (patience != null) _scheduleRetry(patience);
  }

  void _scheduleRetry(NetworkPatience patience) {
    if (_retriesLeft <= 0 || (_retry?.isActive ?? false)) return;
    _retriesLeft--;
    final timer = Timer(patience.retryDelay, () {
      if (ref.mounted) unawaited(_refresh());
    });
    _retry = timer;
    ref.onDispose(timer.cancel);
  }
}
