import 'package:qfl/api/export.dart';

/// Накладывает живой счёт на список тура и поднимает идущие матчи наверх.
///
/// §2.1 требует закрепить идущие матчи сверху. Признак берётся из самих
/// данных (`is_live`), а не из факта присутствия матча в ответе
/// `/matches/live/`: список тура несёт этот признак и в кеше, поэтому
/// офлайн-экран расставляет матчи так же, как онлайн.
///
/// Матчи из `/matches/live/`, не относящиеся к показанному туру, в список не
/// добавляются: пользователь выбрал тур, и чужой матч в нём читался бы как
/// ошибка. Текущий тур бэкенд считает по окну вокруг ближайших матчей
/// (`apps/matches/services.CURRENT_ROUND_WINDOW`), так что идущие матчи в
/// него попадают.
List<MatchList> applyLiveOverlay(
  List<MatchList> roundMatches,
  List<MatchList> live,
) {
  final liveById = {for (final match in live) match.id: match};
  final merged = [
    for (final match in roundMatches) liveById[match.id] ?? match,
  ];

  return [
    ...merged.where((match) => match.isLive),
    ...merged.where((match) => !match.isLive),
  ];
}
