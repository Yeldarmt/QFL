import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/features/fantasy/data/my_team_repository.dart';

/// Репозиторий моей команды.
final myTeamRepositoryProvider = Provider<MyTeamRepository>(
  (ref) => MyTeamRepository(api: ref.watch(apiProvider)),
);

/// Моя команда в текущей серии; `null` — команда ещё не заведена (§4.1).
///
/// Без `CacheFirstLoad`, в отличие от таблицы и матчей: состав — состояние,
/// которое пользователь сам меняет, и показывать его из кеша нельзя
/// (обоснование — в `MyTeamRepository`).
final myTeamProvider = AsyncNotifierProvider<MyTeamController, MyTeam?>(
  MyTeamController.new,
  retry: noAutomaticRetry,
);

/// Загрузка и заведение команды. Логика здесь, а не в виджете (§11).
class MyTeamController extends AsyncNotifier<MyTeam?> {
  @override
  Future<MyTeam?> build() => ref.watch(myTeamRepositoryProvider).fetchMyTeam();

  /// Перечитывает команду с сервера.
  Future<void> refresh() async {
    state = await AsyncValue.guard(
      () => ref.read(myTeamRepositoryProvider).fetchMyTeam(),
    );
  }

  /// Заводит команду с именем [name].
  ///
  /// Ошибку не глотает и в состояние провайдера не кладёт: форма показывает её
  /// рядом с полем ввода и остаётся открытой, а `AsyncError` подменил бы весь
  /// экран сообщением об ошибке — вместе с уже набранным именем.
  Future<void> createTeam(String name) async {
    final team = await ref.read(myTeamRepositoryProvider).createTeam(name);
    if (ref.mounted) state = AsyncData(team);
  }
}
