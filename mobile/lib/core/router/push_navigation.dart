import 'package:qfl/core/router/app_routes.dart';

/// Открывает адрес, который выбрал пуш-слой, так, чтобы у экрана была «назад».
///
/// Экран матча живёт вне `StatefulShellRoute` (`AppRoutes.matchPattern`), и
/// голый `go` открывал его единственным в стеке: без нижней навигации и без
/// возврата, «назад» закрывало приложение. Для адреса матча сначала
/// `go(/matches)` — вкладка «Матчтар» под оболочкой, затем `push` — экран
/// матча поверх неё. Остальные адреса (внутри оболочки) — как раньше, `go`.
///
/// Функции навигации передаются параметрами, а не роутер целиком: так выбор
/// «go или go+push» проверяется без поднятого `GoRouter`.
void navigateFromPush(
  String location, {
  required void Function(String location) go,
  required Future<Object?> Function(String location) push,
}) {
  if (_isMatchLocation(location)) {
    go(AppRoutes.matches);
    push(location).ignore();
    return;
  }
  go(location);
}

bool _isMatchLocation(String location) {
  final path = Uri.tryParse(location)?.path ?? location;
  return path.startsWith('${AppRoutes.matches}/');
}
