import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/time/live_polling.dart';
import 'package:qfl/features/fantasy/data/club_battle_repository.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';

/// Репозиторий битвы клубов.
final clubBattleRepositoryProvider = Provider<ClubBattleRepository>(
  (ref) => ClubBattleRepository(api: ref.watch(apiProvider)),
);

/// Встречи клубов в туре (неделя 12, `PROPOSALS.md` §1).
///
/// Семейство по номеру тура: экран листает туры лентой, и каждый тур — свой
/// ответ. Сессия наблюдается, а не читается, по той же причине, что у
/// расшифровки очков: семейство keep-alive, и без подписки встречи предыдущего
/// пользователя — вместе с его `my_club` — дожили бы до следующего входа.
// Тип семейства (`AsyncNotifierProviderFamily`) из `flutter_riverpod` не
// экспортируется, поэтому написать его слева нельзя — параметры заданы справа.
// ignore: specify_nonobvious_property_types
final roundClubBattleProvider =
    AsyncNotifierProvider.family<
      RoundClubBattleController,
      RoundClubBattle,
      int
    >(RoundClubBattleController.new, retry: noAutomaticRetry);

/// Загрузка встреч одного тура.
class RoundClubBattleController extends AsyncNotifier<RoundClubBattle> {
  /// Создаёт загрузку тура [round].
  RoundClubBattleController(this.round);

  /// Тур, который грузит этот экземпляр.
  final int round;

  @override
  Future<RoundClubBattle> build() {
    if (!ref.watch(sessionProvider)) {
      return Future.error(const ApiBadStatus(statusCode: 401));
    }
    return _load();
  }

  /// Перечитывает встречи с сервера.
  ///
  /// Состояние не сбрасывается в загрузку — как и у расшифровки очков: в идущем
  /// туре обновление приходит само раз в 30 секунд, и спиннер поверх показанных
  /// средних делал бы экран нечитаемым ровно тогда, когда на него смотрят.
  Future<void> refresh() async {
    state = await AsyncValue.guard(_load);
  }

  Future<RoundClubBattle> _load() =>
      ref.read(clubBattleRepositoryProvider).fetchRound(round);
}

/// Таблица битвы за серию.
final clubBattleStandingsProvider =
    AsyncNotifierProvider<ClubBattleStandingsController, List<ClubBattleRow>>(
      ClubBattleStandingsController.new,
      retry: noAutomaticRetry,
    );

/// Загрузка таблицы серии.
class ClubBattleStandingsController extends AsyncNotifier<List<ClubBattleRow>> {
  @override
  Future<List<ClubBattleRow>> build() {
    if (!ref.watch(sessionProvider)) {
      return Future.error(const ApiBadStatus(statusCode: 401));
    }
    return _load();
  }

  /// Перечитывает таблицу с сервера.
  Future<void> refresh() async {
    state = await AsyncValue.guard(_load);
  }

  Future<List<ClubBattleRow>> _load() =>
      ref.read(clubBattleRepositoryProvider).fetchStandings();
}

/// Перечитывает битву идущего тура, пока экран открыт.
///
/// Тот же приём, что у живых очков (`liveRoundPointsProvider`): `isAutoDispose`
/// и есть механизм «пока экран открыт» — без подписчика провайдер уничтожается,
/// а с ним и тикер.
///
/// Статус берётся у СЕРИИ, а не у ответа битвы: битва отдаёт тур номером, без
/// статуса (`RoundClubBattleSerializer`), а серия у экрана и так под рукой —
/// ею же строится лента туров.
///
/// Обновляются обе точки сразу: очки клуба в туре и его место в таблице серии
/// считаются от одних и тех же итогов, и обновить одну — значит показать рядом
/// два числа из разных моментов.
// ignore: specify_nonobvious_property_types
final liveClubBattleProvider = Provider.family<void, int>(
  (ref, round) {
    final isLive = ref.watch(
      fantasySeriesProvider.select(
        (series) =>
            series.value?.value.rounds
                .where((item) => item.round == round)
                .firstOrNull
                ?.status ==
            FantasyRoundStatusEnum.live,
      ),
    );
    if (!isLive) return;

    final ticker = LiveRefreshTicker();
    final subscription = ticker.ticks.listen((_) {
      unawaited(ref.read(roundClubBattleProvider(round).notifier).refresh());
      unawaited(ref.read(clubBattleStandingsProvider.notifier).refresh());
    });
    ref.onDispose(() {
      unawaited(subscription.cancel());
      ticker.dispose();
    });
  },
  isAutoDispose: true,
);
