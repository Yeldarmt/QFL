import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/update/update_providers.dart';
import 'package:qfl/core/update/update_required_screen.dart';

/// Подменяет всё дерево экраном обновления, когда версия устарела (§7).
///
/// Оборачивает приложение целиком, а не встраивается в роутер: маршрут
/// человек может покинуть, а подменённое дерево — нет. По той же причине гейт
/// стоит СНАРУЖИ пуш-слоя: заперев приложение, показывать поверх него баннеры
/// о голах не за чем — версия, которой они адресованы, всё равно не работает.
class UpdateGate extends ConsumerWidget {
  /// Создаёт гейт над [child].
  const UpdateGate({required this.child, super.key});

  /// Обычное дерево приложения.
  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) =>
      ref.watch(updateRequiredProvider) ? const UpdateRequiredScreen() : child;
}
