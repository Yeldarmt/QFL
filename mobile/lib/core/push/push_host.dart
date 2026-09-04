import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/push/push_notification.dart';
import 'package:qfl/core/push/push_providers.dart';
import 'package:qfl/core/router/app_router.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Поднимает пуш-слой и показывает пуши, пришедшие в открытое приложение.
///
/// Виджетом, а не строкой в `main()`, по двум причинам: разрешение
/// спрашивается после первого кадра (решение 7 kickoff этапа 6), а SnackBar
/// требует `ScaffoldMessenger`, который живёт внутри `MaterialApp`.
class PushHost extends ConsumerStatefulWidget {
  /// Создаёт обёртку над деревом приложения.
  const PushHost({required this.child, super.key});

  /// Дерево приложения.
  final Widget child;

  @override
  ConsumerState<PushHost> createState() => _PushHostState();
}

class _PushHostState extends ConsumerState<PushHost> {
  StreamSubscription<PushNotification>? _pushes;
  StreamSubscription<String>? _openings;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted) return;
      final controller = ref.read(pushControllerProvider.notifier);
      // Подписки заводятся ДО `start()`: тап, поднявший приложение из
      // закрытого состояния, разбирается внутри него, а потоки без буфера —
      // подписка позже потеряла бы ровно тот переход, ради которого пуш и
      // нажали.
      _pushes = controller.inAppPushes.listen(_show);
      _openings = controller.openings.listen(_go);
      unawaited(controller.start());
    });
  }

  @override
  void dispose() {
    unawaited(_pushes?.cancel());
    unawaited(_openings?.cancel());
    super.dispose();
  }

  /// Переходит по адресу, который выбрал контроллер.
  void _go(String location) => ref.read(routerProvider).go(location);

  /// Показывает пуш поверх текущего экрана.
  ///
  /// Своим SnackBar, а не системной нотификацией: Android в открытом
  /// приложении её не рисует вовсе, а пакет ради этого дал бы второй путь
  /// навигации рядом с существующим (решение 4 kickoff этапа 6).
  void _show(PushNotification push) {
    final theme = Theme.of(context);
    final link = push.link;

    ScaffoldMessenger.of(context)
      // Предыдущий пуш убирается: в игровой день их может прийти несколько
      // подряд, и очередь SnackBar показывала бы их по четыре секунды каждый
      // уже после того, как повод устарел.
      ..hideCurrentSnackBar()
      ..showSnackBar(
        SnackBar(
          content: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(push.title, style: theme.textTheme.titleSmall),
              if (push.body.isNotEmpty) Text(push.body),
            ],
          ),
          action: link == null
              ? null
              : SnackBarAction(
                  label: AppL10n.of(context).pushOpenAction,
                  onPressed: () =>
                      ref.read(pushControllerProvider.notifier).open(push),
                ),
        ),
      );
  }

  @override
  Widget build(BuildContext context) => widget.child;
}
