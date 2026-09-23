import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/features/fantasy/data/round_summary_repository.dart';

/// Репозиторий сводки тура.
final roundSummaryRepositoryProvider = Provider<RoundSummaryRepository>(
  (ref) => RoundSummaryRepository(api: ref.watch(apiProvider)),
);

/// Сводка тура: среднее и максимум по серии рядом со своим итогом (§6.3).
///
/// Семейством по номеру тура: дом спрашивает последний подведённый, а он
/// меняется по ходу серии.
// Тип семейства (`AsyncNotifierProviderFamily`) из `flutter_riverpod` не
// экспортируется, поэтому написать его слева нельзя — параметры заданы справа.
// ignore: specify_nonobvious_property_types
final roundSummaryProvider =
    AsyncNotifierProvider.family<RoundSummaryController, RoundSummary, int>(
      RoundSummaryController.new,
      retry: noAutomaticRetry,
    );

/// Загрузка сводки одного тура.
class RoundSummaryController extends AsyncNotifier<RoundSummary> {
  /// Создаёт загрузку сводки тура [round].
  RoundSummaryController(this.round);

  /// Номер тура, который грузит этот экземпляр.
  final int round;

  @override
  Future<RoundSummary> build() {
    // Сессия наблюдается по той же причине, что и в расшифровке: семейство
    // keep-alive, ключ у всех один и тот же (номер тура), а в ответе есть
    // `my_total` — то есть без подписки следующий вошедший увидел бы в своём
    // итоге чужой.
    if (!ref.watch(sessionProvider)) {
      return Future.error(const ApiBadStatus(statusCode: 401));
    }
    return ref.read(roundSummaryRepositoryProvider).fetchSummary(round);
  }
}
