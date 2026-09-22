import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/time/countdown.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/features/fantasy/data/deadline.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Обратный отсчёт до дедлайна тура (§8), тикающий только на переднем плане.
///
/// Свой таймер, а не `LiveRefreshTicker` из `core/time`: тот
/// отдаёт поток тиков фиксированного интервала провайдеру, а здесь тикает сам
/// виджет и точность его показа меняется по ходу — «дни и часы» не нужно
/// пересчитывать каждую секунду. Общего между ними — восемь строк про
/// жизненный цикл; выносить их в `core/` ради этого значило бы переписать
/// чужую фичу посреди этапа. Кандидат в общий код отмечен для ds-parity
/// в конце недели.
///
/// Жизненный цикл уважается по той же причине, что и в матчах: свёрнутое
/// приложение таймеров не крутит (а свёрнутая вкладка браузера крутит их раз
/// в минуту), и без тика на возвращении человек увидел бы отсчёт получасовой
/// давности — то есть неверное время до дедлайна, по которому он решает,
/// успевает ли поправить состав.
///
/// Секунда выбрана единственным интервалом намеренно. Реже тикать «дни и
/// часы» дешевле, но переключение шкалы происходит на границе часа, и
/// минутный таймер показывал бы «59 мин» без секунд ещё почти минуту после
/// того, как счёт пошёл на минуты. Перерисовка одной строки раз в секунду
/// стоит меньше, чем эта ветка — но только пока экран виден, поэтому тик и
/// гейтится передним планом, как в `LiveRefreshTicker`.
class DeadlineCountdown extends ConsumerStatefulWidget {
  /// Создаёт отсчёт до [deadline].
  ///
  /// [onExpired] зовётся один раз, когда дедлайн проходит при открытом
  /// экране: экран обязан перейти в режим чтения без перезагрузки.
  const DeadlineCountdown({
    required this.deadline,
    this.onExpired,
    super.key,
  });

  /// Момент дедлайна тура.
  final DateTime deadline;

  /// Дедлайн прошёл, пока экран был открыт.
  final VoidCallback? onExpired;

  @override
  ConsumerState<DeadlineCountdown> createState() => _DeadlineCountdownState();
}

class _DeadlineCountdownState extends ConsumerState<DeadlineCountdown> {
  Timer? _timer;
  AppLifecycleListener? _lifecycle;
  late Duration _remaining;

  // Виджет создаётся, когда экран показан, — значит приложение на переднем
  // плане: до первого события жизненного цикла считаем именно так.
  bool _isForeground = true;

  @override
  void initState() {
    super.initState();
    _remaining = _measure();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (_isForeground) _tick();
    });
    _lifecycle = AppLifecycleListener(onStateChange: _onLifecycleState);
  }

  @override
  void didUpdateWidget(DeadlineCountdown oldWidget) {
    super.didUpdateWidget(oldWidget);
    // Дедлайн приезжает с сервера и может сдвинуться при обновлении экрана
    // (`setup_fantasy_rounds` двигает его за календарём).
    if (oldWidget.deadline != widget.deadline) _tick();
  }

  @override
  void dispose() {
    _timer?.cancel();
    _lifecycle?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final l10n = AppL10n.of(context);

    return Text(
      _remaining == Duration.zero
          ? l10n.fantasyRoundLocked
          : countdownLabel(_remaining, l10n),
      style: theme.textTheme.titleMedium,
    );
  }

  Duration _measure() =>
      remainingUntil(widget.deadline, ref.read(clockProvider)());

  void _onLifecycleState(AppLifecycleState state) {
    final wasForeground = _isForeground;
    _isForeground = state == AppLifecycleState.resumed;
    // Возвращение из фона — отдельный повод пересчитать, а не ждать
    // следующего тика: пока приложение было свёрнуто, таймер стоял, а в
    // свёрнутой вкладке браузера тикал раз в минуту.
    if (_isForeground && !wasForeground) _tick();
  }

  void _tick() {
    final now = _measure();
    if (now == _remaining || !mounted) return;

    final expired = _remaining != Duration.zero && now == Duration.zero;
    setState(() => _remaining = now);
    if (expired) _notifyExpired();
  }

  /// Сообщает экрану о закрытии тура ПОСЛЕ кадра, а не внутри него.
  ///
  /// `_tick` зовётся не только таймером: `didUpdateWidget` дёргает его в фазе
  /// построения кадра, а дедлайн приезжает с сервера уже прошедшим, когда
  /// человек тянет вниз экран тура, закрывшегося минуту назад. Экран отвечает
  /// на закрытие `setState`, и `setState` предка во время build роняет кадр
  /// целиком — «Моя команда» показывала красную плашку вместо состава
  /// (найдено прогоном на эмуляторе, этап 5 недели 10).
  ///
  /// Задержка в один кадр здесь ничего не стоит: экран и так перерисовывается
  /// этим же кадром, а замок доезжает следующим.
  void _notifyExpired() {
    final onExpired = widget.onExpired;
    if (onExpired == null) return;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted) onExpired();
    });
  }
}

/// Подпись остатка [remaining] на текущем языке.
///
/// Компоненты обрезаются вниз, а не округляются: «1 сағ 0 мин» за секунду до
/// часа обещало бы больше времени, чем осталось, а решение «успею ли
/// поправить состав» человек принимает именно по этой строке.
String countdownLabel(Duration remaining, AppL10n l10n) =>
    switch (scaleFor(remaining)) {
      CountdownScale.days => l10n.fantasyCountdownDays(
        remaining.inDays,
        remaining.inHours % Duration.hoursPerDay,
      ),
      CountdownScale.hours => l10n.fantasyCountdownHours(
        remaining.inHours,
        remaining.inMinutes % Duration.minutesPerHour,
      ),
      CountdownScale.minutes => l10n.fantasyCountdownMinutes(
        remaining.inMinutes,
        remaining.inSeconds % Duration.secondsPerMinute,
      ),
    };
