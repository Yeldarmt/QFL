/// Данные для тестов экрана матчей — форма ответов повторяет бэкенд.
library;

/// Клуб в сокращённом виде, как его отдаёт список матчей.
Map<String, Object?> team(int id, String name) => {
      'id': id,
      'name': name,
      'name_ru': name,
      'name_kk': name,
      'name_en': name,
      'short_name': '',
      'logo_url': '',
      'primary_color': '',
    };

/// Матч списка. Значения по умолчанию — «матч не начинался».
Map<String, Object?> match({
  required int id,
  required int round,
  String home = 'Оқжетпес',
  String away = 'Елімай',
  int homeId = 1,
  int awayId = 2,
  String status = 'scheduled',
  bool isLive = false,
  int? homeScore,
  int? awayScore,
  int? minute,
  String kickoffAt = '2026-03-07T14:00:00+05:00',
  bool tentative = false,
}) =>
    {
      'id': id,
      'tournament': 1,
      'season': 2026,
      'round': round,
      'stage_name': 'Тур $round',
      'home_team': team(homeId, home),
      'away_team': team(awayId, away),
      'kickoff_at': kickoffAt,
      'is_schedule_tentative': tentative,
      'status': status,
      'is_live': isLive,
      'minute': minute,
      'half': null,
      'live_phase': null,
      'home_score': homeScore,
      'away_score': awayScore,
      'home_penalty_score': null,
      'away_penalty_score': null,
      'attendance': null,
    };

/// Страница списка матчей.
Map<String, Object?> matchesPage(
  List<Map<String, Object?>> matches, {
  String? next,
}) =>
    {'next': next, 'previous': null, 'results': matches};

/// Тур в сводке календаря.
Map<String, Object?> round(int number, {bool isCurrent = false}) => {
      'round': number,
      'matches': 8,
      'first_kickoff_at': '2026-03-07T14:00:00+05:00',
      'last_kickoff_at': '2026-03-09T18:00:00+05:00',
      'finished': isCurrent ? 4 : 8,
      'is_current': isCurrent,
    };

/// Ответ `/config/`.
Map<String, Object?> config({
  int? currentRound = 2,
  List<Map<String, Object?>> zones = const [],
}) =>
    {
      'min_app_version': '1.0.0',
      'club_logos_enabled': false,
      'languages': ['kk', 'ru', 'en'],
      'default_language': 'kk',
      'timezone': 'Asia/Almaty',
      'tournament': null,
      'current_season': 2026,
      'current_round': currentRound,
      'rounds_total': 26,
      'standing_zones': zones,
    };

/// Строка турнирной таблицы.
Map<String, Object?> standing({
  required int position,
  required int teamId,
  required String teamName,
  String zone = '',
  String form = 'WWDLW',
  int? played = 22,
  int? points = 40,
  int? positionChange,
}) =>
    {
      'id': position,
      'team': team(teamId, teamName),
      'season': 2026,
      'position': position,
      'position_change': positionChange,
      'played': played,
      'wins': 12,
      'draws': 4,
      'losses': 6,
      'goals_for': 30,
      'goals_against': 20,
      'goal_difference': 10,
      'points': points,
      'form': form,
      'zone': zone,
      'total_yellow_cards': 40,
      'total_red_cards': 2,
    };

/// Зона турнирной таблицы в ответе `/config/`.
Map<String, Object?> standingZone({
  required String code,
  required String name,
  required String color,
  required int from,
  required int to,
}) =>
    {
      'code': code,
      'name': name,
      'name_kk': name,
      'name_ru': name,
      'name_en': name,
      'color': color,
      'position_from': from,
      'position_to': to,
    };
