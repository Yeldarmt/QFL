import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_call.dart';

/// Сводка тура: среднее и максимум очков по серии рядом со своим итогом (§6.3).
///
/// Своим репозиторием, а не методом в `RoundPointsRepository`: тот везёт
/// расшифровку — состав, каждое начисление и матчи тура, — а здесь три числа
/// для дома. Общего у них только путь `rounds/{round}/`.
///
/// Кеша нет по той же причине, что и у расшифровки: в статусах `live` и
/// `provisional` числа меняются от тика пересчёта к тику (§6.4), и среднее из
/// кеша спорило бы со своим же итогом, стоящим на доме рядом.
class RoundSummaryRepository {
  /// Создаёт репозиторий.
  RoundSummaryRepository({required this.api});

  /// Клиент API.
  final QflApi api;

  /// Сводка тура [round] — номером тура в серии, а не идентификатором.
  Future<RoundSummary> fetchSummary(int round) =>
      callApi(() => api.v1.v1FantasyRoundsSummaryRetrieve(round: round));
}
