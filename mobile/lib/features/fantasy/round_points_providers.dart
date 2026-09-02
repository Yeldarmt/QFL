import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/time/live_polling.dart';
import 'package:qfl/features/fantasy/data/round_breakdown.dart';
import 'package:qfl/features/fantasy/data/round_points_repository.dart';


/// Какую расшифровку смотрим: тур серии и чью команду.
///
/// Запись, а не два параметра: у семейства Riverpod ключ один, а сравниваются
/// записи по значениям — то есть свой тур 26 и чужой тур 26 получают разные
/// провайдеры, как и должны.
typedef PointsQuery = ({int round, int? team});

/// Репозиторий расшифровки очков.
final roundPointsRepositoryProvider = Provider<RoundPointsRepository>(
  (ref) => RoundPointsRepository(api: ref.watch(apiProvider)),
);

/// Расшифровка очков за тур (§4.3).
///
/// Без кеша — обоснование в `RoundPointsRepository`.
// Тип семейства (`AsyncNotifierProviderFamily`) из `flutter_riverpod` не
// экспортируется, поэтому написать его слева нельзя — параметры заданы справа.
// ignore: specify_nonobvious_property_types
final roundPointsProvider =
    AsyncNotifierProvider.family<
      RoundPointsController,
      RoundBreakdown,
      PointsQuery
    >(
      RoundPointsController.new,
      retry: noAutomaticRetry,
    );

/// Загрузка расшифровки одного тура.
class RoundPointsController extends AsyncNotifier<RoundBreakdown> {
  /// Создаёт загрузку по запросу [query].
  RoundPointsController(this.query);

  /// Тур и команда, которые грузит этот экземпляр.
  final PointsQuery query;

  @override
  Future<RoundBreakdown> build() {
    // Сессия НАБЛЮДАЕТСЯ, а не просто читается, и это не формальность.
    // Семейство keep-alive (у `.family` это значение по умолчанию), поэтому без
    // подписки расшифровка предыдущего пользователя дожила бы до следующего
    // входа: ключ семейства у своей команды одинаковый у всех — `team: null`,
    // — и новый вошедший получил бы из кеша ЧУЖИЕ очки. То же правило уже
    // записано в `myTeamProvider`, здесь оно было пропущено.
    if (!ref.watch(sessionProvider)) {
      return Future.error(const ApiBadStatus(statusCode: 401));
    }
    return _load();
  }

  /// Перечитывает расшифровку с сервера.
  ///
  /// Состояние не сбрасывается в загрузку: в идущем туре обновление приходит
  /// раз в 30 секунд само, и мигать спиннером на уже показанных числах значило
  /// бы делать экран нечитаемым ровно тогда, когда на него и смотрят.
  Future<void> refresh() async {
    state = await AsyncValue.guard(_load);
  }

  Future<RoundBreakdown> _load() async {
    final points = await ref
        .read(roundPointsRepositoryProvider)
        .fetchPoints(query.round, team: query.team);
    return RoundBreakdown.of(points);
  }
}

/// Перечитывает расшифровку идущего тура, пока экран открыт (§4.3).
///
/// Тот же приём, что у живого матча (`liveMatchProvider`): `isAutoDispose` и
/// есть механизм «пока экран открыт» — без подписчика провайдер уничтожается, а
/// с ним и тикер. Опрашивается только `live`: в `provisional` матчи сыграны и
/// числа меняет разве что поздняя правка источника, а `final` не меняется
/// вовсе.
// ignore: specify_nonobvious_property_types
final liveRoundPointsProvider = Provider.family<void, PointsQuery>(
  (ref, query) {
    final isLive = ref.watch(
      roundPointsProvider(query).select(
        (points) =>
            points.value?.round.round.status == FantasyRoundStatusEnum.live,
      ),
    );
    if (!isLive) return;

    final ticker = LiveRefreshTicker();
    final subscription = ticker.ticks.listen((_) {
      unawaited(ref.read(roundPointsProvider(query).notifier).refresh());
    });
    ref.onDispose(() {
      unawaited(subscription.cancel());
      ticker.dispose();
    });
  },
  isAutoDispose: true,
);
