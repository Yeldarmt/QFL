import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/cache/cached.dart';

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
  /// Сеть молчит — на экране остаются показанные данные, но помеченные
  /// несвежими: §3.4 требует плашку «данные от HH:MM» вместо экрана ошибки,
  /// и без этой пометки экран, открытый до потери сети, продолжал бы молча
  /// показывать устаревающие цифры как свежие (находка devtools-verify на
  /// этапе 5).
  Future<void> refresh() async {
    try {
      final fresh = await fetch();
      // Экран мог закрыться, пока шёл запрос: запись в состояние
      // уничтоженного провайдера — это исключение на ровном месте.
      if (ref.mounted) state = AsyncData(fresh);
    } on ApiException {
      // `mounted` проверяется до чтения состояния: у уничтоженного провайдера
      // обращение к `state` само по себе бросает исключение.
      if (!ref.mounted) return;
      final shown = state.value;
      if (shown != null && !shown.isStale) {
        state = AsyncData(
          Cached(
            value: shown.value,
            fetchedAt: shown.fetchedAt,
            isStale: true,
          ),
        );
      }
    }
  }
}
