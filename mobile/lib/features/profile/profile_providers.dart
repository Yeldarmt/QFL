import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/features/leagues/leagues_providers.dart';
import 'package:qfl/features/profile/data/profile_repository.dart';

/// Репозиторий профиля.
final profileRepositoryProvider = Provider<ProfileRepository>(
  (ref) => ProfileRepository(api: ref.watch(apiProvider)),
);

/// Мой профиль с бэкенда; `null` — аккаунта нет.
///
/// Наличие входа проверяется здесь, а не на экране: `/api/v1/me/` — путь из
/// списка защищённых, и без аккаунта запрос по нему вернул бы `401`, то есть
/// гость видел бы в профиле ошибку вместо ровно того же профиля без блока
/// аккаунта. Заодно `watch` на сессии делает провайдер зависимым от неё:
/// вход перезапрашивает профиль, выход обнуляет его без отдельного вызова.
///
/// Ответ **не кешируется**. `CacheFirstLoad` держит правило §3.4 для
/// справочных данных, а здесь показываются телефон и любимый клуб: первый
/// пользователю известен лучше, чем нам, а второй он же и меняет — то есть
/// это состояние, а не справочные данные. Класть их в общую базу кеша рядом с
/// матчами значило бы завести персональные данные там, где их до сих пор не
/// было, и заново решать, чем их чистить на выходе из аккаунта.
final meProvider = AsyncNotifierProvider<MeController, Me?>(
  MeController.new,
  retry: retryNetworkFailures,
);

/// Профиль и правка любимого клуба. Логика здесь, а не в виджете (§11).
class MeController extends AsyncNotifier<Me?> {
  @override
  Future<Me?> build() async {
    if (!ref.watch(sessionProvider)) return null;
    return ref.read(profileRepositoryProvider).fetchMe();
  }

  /// Ставит любимый клуб [teamId] (`null` — снимает выбор) (§4.5).
  ///
  /// Список лиг после этого перечитывается: клубная лига заводится не
  /// действием, а этим полем (`leagues._auto_league_cards` на стороне
  /// сервера), и без перечитывания она появилась бы в списке только после
  /// следующего жеста «потянуть вниз» — то есть выбор клуба выглядел бы
  /// несработавшим.
  Future<void> setFavoriteClub(int? teamId) async {
    final current = state.value;
    if (current == null) return;

    final updated = await ref
        .read(profileRepositoryProvider)
        .setFavoriteClub(current, teamId);
    if (!ref.mounted) return;
    state = AsyncData(updated);
    await ref.read(myLeaguesProvider.notifier).refresh();
  }
}
