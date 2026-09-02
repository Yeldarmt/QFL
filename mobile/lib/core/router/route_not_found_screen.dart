import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/router/app_routes.dart';
import 'package:qfl/core/widgets/status_view.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Экран неизвестного адреса.
///
/// Нужен из-за схемы `qfl://`, зарегистрированной без ограничения пути
/// (`AndroidManifest.xml`, `CFBundleURLTypes`): приложение открывает ЛЮБАЯ
/// ссылка этой схемы, а не только приглашение в лигу. Обрезанная в мессенджере
/// ссылка, опечатка в адресе или диплинк из будущей версии приложения приводят
/// на адрес, которого в роутере нет, и без этого экрана человек увидел бы
/// отладочную страницу `go_router` — красный английский текст с текстом
/// исключения. Проверено живьём на этапе 8, до появления этого экрана.
///
/// Молча уводить на стартовый экран вместо показа причины — хуже: тогда
/// сломанный диплинк из пуша (неделя 7) выглядел бы как «ссылка ничего не
/// делает», и искать его было бы нечем.
class RouteNotFoundScreen extends ConsumerWidget {
  /// Создаёт экран неизвестного адреса.
  const RouteNotFoundScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final l10n = AppL10n.of(context);

    return Scaffold(
      // Без шапки: на экран приходят ссылкой снаружи, стека под ним нет — то
      // есть кнопке возврата некуда вести, а заголовок продублировал бы то,
      // что и так стоит в теле. Выход отсюда один, и он ниже кнопкой.
      body: StatusView(
        icon: Icons.link_off,
        title: l10n.routeNotFoundTitle,
        body: l10n.routeNotFoundBody,
        action: FilledButton(
          // `go`, а не `pop`: на этот экран приходят ссылкой снаружи, и
          // возвращать некуда — стека под ним нет. Сессия читается здесь, а
          // не берётся из роутера: между запуском и этим касанием человек мог
          // войти, и тогда его дом — фэнтези, а не матчи.
          onPressed: () => context.go(
            AppRoutes.start(hasSession: ref.read(sessionProvider)),
          ),
          child: Text(l10n.routeNotFoundAction),
        ),
      ),
    );
  }
}
