import 'dart:async';

import 'package:flutter/widgets.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';

/// Как часто перечитывается живой счёт.
///
/// §6.4 задавал минуту, неделя 2 уменьшила интервал до 30 секунд из-за §5.2
/// (очки фэнтези должны меняться на глазах). Бэкенд к такой частоте готов:
/// `/matches/live/` кешируется у него на 10 секунд (`LIVE_CACHE_SEC`).
const liveRefreshInterval = Duration(seconds: 30);

/// Моменты, когда пора перечитать живой счёт.
///
/// В `core/time/`, а не в `features/matches/`: тикером пользуются две фичи —
/// живой счёт матчей и живые очки фэнтези, — и импорт через границу фичи (его
/// завела неделя 6) делал бы очки зависимыми от матчей без всякой на то
/// причины.
///
/// Тикает раз в [liveRefreshInterval], но только пока приложение на переднем
/// плане, и обязательно сразу после возвращения из фона: свёрнутое
/// приложение таймеров не крутит (а свёрнутая вкладка браузера крутит их
/// раз в минуту), и без этого тика пользователь смотрел бы на счёт получасовой
/// давности до следующего срабатывания.
class LiveRefreshTicker {
  /// Запускает тикер.
  LiveRefreshTicker({Duration interval = liveRefreshInterval}) {
    _timer = Timer.periodic(interval, (_) {
      if (_isForeground) _controller.add(null);
    });
    _lifecycle = AppLifecycleListener(onStateChange: _onLifecycleState);
  }

  final _controller = StreamController<void>();
  late final Timer _timer;
  late final AppLifecycleListener _lifecycle;

  // Тикер создаётся, когда экран показан, — значит приложение на переднем
  // плане: до первого события жизненного цикла считаем именно так.
  bool _isForeground = true;

  /// Моменты обновления.
  Stream<void> get ticks => _controller.stream;

  /// Останавливает тикер.
  void dispose() {
    _timer.cancel();
    _lifecycle.dispose();
    unawaited(_controller.close());
  }

  void _onLifecycleState(AppLifecycleState state) {
    final wasForeground = _isForeground;
    _isForeground = state == AppLifecycleState.resumed;
    if (_isForeground && !wasForeground) _controller.add(null);
  }
}

/// Поток идущих матчей: [fetch] при подписке и на каждом тике [ticks].
///
/// Ошибка запроса не роняет поток и не показывается пользователю: живой счёт
/// — надстройка над списком тура, и его отсутствие уже объясняет плашка
/// «данные от HH:MM» на самом списке. Экран, упавший из-за неудачного опроса
/// живого счёта, потерял бы и то, что показывал.
Stream<List<MatchList>> pollLiveMatches({
  required Future<List<MatchList>> Function() fetch,
  required Stream<void> ticks,
}) =>
    _withStartupTick(ticks)
        .asyncMap((_) => _tryFetch(fetch))
        .where((matches) => matches != null)
        .cast<List<MatchList>>();

/// Тики плюс один сразу при подписке: экран не должен ждать полминуты, чтобы
/// узнать про идущий матч.
///
/// Написано без `async*` намеренно, и это не стилистика: генератор, стоящий
/// на `await for`, при отмене подписки не завершается, пока не закроют
/// источник тиков, — а закрывает его тот же провайдер, который отписывается.
/// Такая пара зависала бы при уходе с экрана (проверено тестом на отмену).
Stream<void> _withStartupTick(Stream<void> ticks) =>
    Stream<void>.multi((controller) {
      controller.add(null);
      final subscription = ticks.listen(
        controller.add,
        onError: controller.addError,
        onDone: controller.close,
      );
      controller.onCancel = subscription.cancel;
    });

Future<List<MatchList>?> _tryFetch(
  Future<List<MatchList>> Function() fetch,
) async {
  try {
    return await fetch();
  } on ApiException {
    return null;
  }
}
