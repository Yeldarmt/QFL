import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/startup/launch_screen.dart';

/// Держит экран загрузки, пока не известен `/config/`, — но не дольше
/// [patience].
///
/// Ждать есть чего: из конфига приходит минимальная версия, и без гейта
/// устаревшее приложение успевало мелькнуть интерфейсом, прежде чем
/// `UpdateGate` заменял его экраном обновления. Обычно ожидание незаметно:
/// `configProvider` отдаёт сохранённый ответ раньше сети, и экран загрузки
/// живёт столько же, сколько чтение кеша.
///
/// Потолок — ради первого запуска при слабой сети (§3.4): кеша ещё нет, и
/// без него человек смотрел бы на заставку до таймаута запроса. По истечении
/// [patience] приложение открывается на дефолтах, как и до гейта (решение
/// kickoff этапа 6c QFL-closed-test, гейт A). Ошибка запроса гейт снимает
/// сразу: ждать после неё нечего, повторы идут уже за открытым приложением.
///
/// Снятый гейт не возвращается: конфиг перезапрашивается и при смене языка,
/// и заставка посреди работы читалась бы как перезапуск приложения.
class StartupGate extends ConsumerStatefulWidget {
  /// Создаёт гейт над [child].
  const StartupGate({required this.child, super.key});

  /// Сколько ждать конфиг, прежде чем открыть приложение без него.
  static const patience = Duration(seconds: 2);

  /// Приложение под гейтом.
  final Widget child;

  @override
  ConsumerState<StartupGate> createState() => _StartupGateState();
}

class _StartupGateState extends ConsumerState<StartupGate> {
  late final Timer _patience;

  bool _lifted = false;

  @override
  void initState() {
    super.initState();
    _patience = Timer(StartupGate.patience, _lift);
  }

  @override
  void dispose() {
    _patience.cancel();
    super.dispose();
  }

  void _lift() {
    _patience.cancel();
    if (mounted && !_lifted) setState(() => _lifted = true);
  }

  @override
  Widget build(BuildContext context) {
    if (_lifted) return widget.child;

    final known = ref.watch(
      configProvider.select((config) => config.hasValue || config.hasError),
    );
    if (!known) return const LaunchScreen();

    // Флаг ставится без `setState`: решение уже принято в этом кадре, а
    // следующая сборка не должна снова смотреть на конфиг, который к тому
    // времени может перезагружаться.
    _patience.cancel();
    _lifted = true;
    return widget.child;
  }
}
