/// Данные для тестов экрана матчей — форма ответов повторяет бэкенд.
library;

import 'dart:convert';

import 'fake_backend.dart';

/// Клуб в сокращённом виде, как его отдаёт список матчей.
///
/// Он же годится справочнику клубов (`/api/v1/teams/`): город и стадион —
/// поля полного `Team`, а сокращённый `TeamShort` их просто не читает. Один
/// строитель на оба места намеренно — иначе фикстура клуба заводится в каждом
/// файле заново (находка чекеров этапа 3 недели 10).
Map<String, Object?> team(
  int id,
  String name, {
  String shortName = '',
  String logoUrl = '',
  String kitImageUrl = '',
  // Нужен нулевым по умолчанию отдельным параметром, а не только пустой
  // строкой: два файла лиг заводили клуб с `primary_color: null` — свести их
  // в этот builder молча означало бы подменить null пустой строкой (находка
  // финального pro-review недели 12).
  String? primaryColor = '',
}) => {
  'id': id,
  'name': name,
  'name_ru': name,
  'name_kk': name,
  'name_en': name,
  'short_name': shortName,
  'city': '',
  'stadium': null,
  'logo_url': logoUrl,
  'primary_color': primaryColor,
  // Цвета формы бэкенд отдаёт всегда непустыми: он разрешает цепочку
  // «форма → фирменный цвет → нейтральный» сам (§4.1).
  'kit_primary_color': '#5A6068',
  'kit_secondary_color': '#FFFFFF',
  'kit_image_url': kitImageUrl,
};

/// Конверт отказа, как его собирает `config/exceptions.py`.
///
/// Был пятью байт-в-байт идентичными копиями по файлам (`sign_in_test.dart`,
/// `sign_in_telegram_test.dart`, `my_team_test.dart`, `squad_edit_test.dart`,
/// `leagues_test.dart`) — сведён финальным dedup-пассом недели 12.
Map<String, Object?> refusal(String code) => {
  'code': code,
  'detail': 'Текст для логов, пользователю не показывается.',
  'fields': null,
};

/// Тело последнего запроса на [path] — уже разобранным JSON, а не строкой.
///
/// Было четырьмя копиями, решавшими на вид одно и то же, а на деле — две
/// разные половины одной задачи (найдено финальным pro-review недели 12):
/// `FakeBackend` записывает `RequestOptions.data` таким, каким его отдал
/// Dio-интерсептор, — иногда уже разобранной картой, иногда сырой
/// JSON-строкой (нужна условная ветка), а иногда картой, в которой лежат не
/// JSON-скаляры, а сырые Dart-объекты (`PlatformEnum.android`,
/// `LanguageEnum.ru` в `push_controller_test.dart`) — их и разбирает
/// повторный `jsonEncode`/`jsonDecode`: `dart:convert` рекурсивно зовёт
/// `toJson()` на всём, что само не JSON, и отдаёт обратно чистую карту.
/// Один из старых вариантов делал только первое, другой — только второе;
/// здесь оба, по очереди, и для карты без Dart-объектов внутри второй шаг —
/// бесплатный no-op.
Map<String, Object?> lastBody(FakeBackend backend, String path) {
  final request = backend.requests.lastWhere((request) => request.path == path);
  final data = request.data;
  final parsed = data is String ? jsonDecode(data) : data;
  return jsonDecode(jsonEncode(parsed)) as Map<String, Object?>;
}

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
}) => {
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
}) => {'next': next, 'previous': null, 'results': matches};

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
  List<Map<String, Object?>> difficulty = const [],
  bool clubLogosEnabled = false,
  bool clubKitImagesEnabled = false,
  bool playerPhotosEnabled = false,
  String minAppVersion = '1.0.0',
  String storeUrlIos = '',
  String storeUrlAndroid = '',
  bool appleSignInEnabled = false,
  String telegramClientId = '',
  List<String> telegramSignInPlatforms = const [],
}) => {
  'min_app_version': minAppVersion,
  // Пусто по умолчанию — так отвечает и бэкенд, пока приложение не
  // опубликовано (§10).
  'store_url_ios': storeUrlIos,
  'store_url_android': storeUrlAndroid,
  'club_logos_enabled': clubLogosEnabled,
  'club_kit_images_enabled': clubKitImagesEnabled,
  'player_photos_enabled': playerPhotosEnabled,
  // Выключено по умолчанию — так отвечает бэкенд с пустым
  // `QFL_APPLE_CLIENT_IDS`, и кнопки входа через Apple на экране нет.
  'apple_sign_in_enabled': appleSignInEnabled,
  // Пусто по умолчанию — так отвечает бэкенд без `QFL_TELEGRAM_CLIENT_ID`,
  // и кнопки входа через Telegram на экране нет. Тесты кнопки заполняют
  // оба поля явно: показывает её сервер, а не сборка.
  'telegram_client_id': telegramClientId,
  'telegram_sign_in_platforms': telegramSignInPlatforms,
  'languages': ['kk', 'ru', 'en'],
  'default_language': 'kk',
  'timezone': 'Asia/Almaty',
  'tournament': null,
  'current_season': 2026,
  'current_round': currentRound,
  'rounds_total': 26,
  'standing_zones': zones,
  'fixture_difficulty': difficulty,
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
}) => {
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
}) => {
  'code': code,
  'name': name,
  'name_kk': name,
  'name_ru': name,
  'name_en': name,
  'color': color,
  'position_from': from,
  'position_to': to,
};

/// Уровень шкалы сложности соперника в ответе `/config/`.
Map<String, Object?> difficultyLevel({
  required int level,
  required String name,
  required String color,
}) => {
  'level': level,
  'name': name,
  'name_kk': name,
  'name_ru': name,
  'name_en': name,
  'color': color,
};

/// Клуб целиком, как его отдаёт `/teams/` и `/teams/{id}/`.
///
/// Стадиона, фирменных цветов и казахского города нет по умолчанию: живой
/// источник не отдаёт их ни у одного из шестнадцати клубов, и фикстура,
/// заполненная «как хотелось бы», прятала бы именно тот случай, который
/// экрану приходится обрабатывать.
Map<String, Object?> fullTeam(
  int id,
  String name, {
  String city = '',
  String logoUrl = '',
  int? foundedYear,
}) => {
  'id': id,
  'name': name,
  'name_kk': name,
  'name_ru': name,
  'name_en': name,
  'short_name': '',
  'city': city,
  'city_kk': '',
  'logo_url': logoUrl,
  'primary_color': '',
  'secondary_color': '',
  'accent_color': '',
  'kit_primary_color': '#5A6068',
  'kit_secondary_color': '#FFFFFF',
  'kit_image_url': '',
  'founded_year': foundedYear,
  'website': '',
  'stadium': null,
};

/// Игрок в составе клуба и в карточке.
Map<String, Object?> player({
  required int id,
  required String name,
  String position = 'MID',
  int? jerseyNumber = 10,
  String countryCode = 'KZ',
  String countryName = 'Казахстан',
  bool isLegionnaire = false,
  int teamId = 1,
  String teamName = 'Қайрат',
  List<Map<String, Object?>>? seasonStats,
  String photoUrlAvatar = '',
  String photoUrlLarge = '',
}) => {
  'id': id,
  'name': name,
  'name_kk': '',
  'name_en': '',
  'first_name': name.split(' ').first,
  'last_name': name.split(' ').last,
  'team': team(teamId, teamName),
  'position': position,
  'jersey_number': jerseyNumber,
  'country_code': countryCode,
  'country_name': countryName,
  'birthday': null,
  'height_cm': null,
  'weight_kg': null,
  'is_legionnaire': isLegionnaire,
  // Пусто по умолчанию: фото есть не у всех — замер недели 9 нашёл
  // 32 игрока из 502 без него, и силуэт на их месте штатный случай.
  'photo_url_avatar': photoUrlAvatar,
  'photo_url_large': photoUrlLarge,
  'season_stats': ?seasonStats,
};

/// Статистика игрока за сезон.
Map<String, Object?> seasonStats({
  int season = 2026,
  int appearances = 20,
  int goals = 7,
  int assists = 3,
  int cleanSheets = 0,
  int goalsConceded = 0,
}) => {
  'season': season,
  'appearances': appearances,
  'starts': 18,
  'minutes_played': 1620,
  'goals': goals,
  'assists': assists,
  'penalties_scored': 1,
  'yellow_cards': 4,
  'red_cards': 0,
  'clean_sheets': cleanSheets,
  'goals_conceded': goalsConceded,
  'computed_at': '2026-08-29T10:00:00Z',
};

/// Стадион в детали матча.
///
/// `name_kk` пуст: живой источник не заполнил его ни у одного из
/// восемнадцати стадионов, и фикстура «как хотелось бы» прятала бы ровно тот
/// случай, который экран и обрабатывает.
Map<String, Object?> stadium({
  int id = 21,
  String name = 'Оқжетпес',
  String city = 'Көкшетау',
}) => {
  'id': id,
  'name': name,
  'name_kk': '',
  'name_ru': name,
  'name_en': name,
  'city': city,
  'city_kk': '',
  'capacity': null,
  'field_type': 'artificial',
  'address': '',
};

/// Игрок в справочнике участников матча.
Map<String, Object?> matchPlayer({
  required int id,
  required String name,
  String? firstName,
  String? lastName,
  String position = 'MID',
  String photoUrlAvatar = '',
}) => {
  'id': id,
  'name': name,
  'name_kk': '',
  'name_en': '',
  'first_name': firstName ?? name.split(' ').first,
  'last_name': lastName ?? name.split(' ').last,
  'position': position,
  'photo_url_avatar': photoUrlAvatar,
};

/// Событие матча.
Map<String, Object?> matchEvent({
  required int id,
  required String type,
  required int minute,
  required int teamId,
  required int playerId,
  int? assistPlayerId,
  int? relatedPlayerId,
  int? half = 1,
  bool isVoided = false,
}) => {
  'id': id,
  'event_type': type,
  'minute': minute,
  'half': half,
  'team': teamId,
  'player': playerId,
  'assist_player': assistPlayerId,
  'related_player': relatedPlayerId,
  'is_voided': isVoided,
};

/// Заявка игрока на матч.
Map<String, Object?> lineupSlot({
  required int id,
  required int teamId,
  required int playerId,
  required bool isStarter,
  int jerseyNumber = 10,
  String position = 'MID',
  bool isCaptain = false,
}) => {
  'id': id,
  'team': teamId,
  'player': playerId,
  'jersey_number': jerseyNumber,
  'position': position,
  'field_position': 'C',
  'is_starter': isStarter,
  'is_captain': isCaptain,
};

/// Матч целиком, как его отдаёт `/matches/{id}/`.
///
/// По умолчанию — сыгранный матч без событий и составов: их добавляет тест,
/// которому они нужны. Так фикстура не обещает экрану данных, которых у
/// запланированного матча не бывает.
Map<String, Object?> matchDetail({
  required int id,
  int round = 2,
  String home = 'Оқжетпес',
  String away = 'Елімай',
  int homeId = 1,
  int awayId = 2,
  String status = 'finished',
  bool isLive = false,
  int? homeScore = 1,
  int? awayScore = 1,
  int? minute,
  int? attendance = 1500,
  String referee = 'Данияр Сахи',
  String homeFormation = '3-4-3',
  String awayFormation = '4-2-3-1',
  String homeCoach = 'Ринат Әлиев',
  String awayCoach = 'Андрей Карпович',
  String ticketUrl = '',
  String protocolUrl = '',
  bool isFreeEntry = false,
  String kickoffAt = '2026-03-07T14:00:00+05:00',
  List<Map<String, Object?>> events = const [],
  List<Map<String, Object?>> lineups = const [],
  List<Map<String, Object?>> players = const [],
}) => {
  'id': id,
  'tournament': 1,
  'season': 2026,
  'round': round,
  'stage_name': '',
  'home_team': team(homeId, home),
  'away_team': team(awayId, away),
  'kickoff_at': kickoffAt,
  'is_schedule_tentative': false,
  'status': status,
  'is_live': isLive,
  'minute': minute,
  'half': null,
  'live_phase': '',
  'home_score': homeScore,
  'away_score': awayScore,
  'home_penalty_score': null,
  'away_penalty_score': null,
  'stadium': stadium(),
  'attendance': attendance,
  'referee': referee,
  'protocol_url': protocolUrl,
  'ticket_url': ticketUrl,
  'is_free_entry': isFreeEntry,
  'home_formation': homeFormation,
  'away_formation': awayFormation,
  'home_coach': homeCoach,
  'away_coach': awayCoach,
  'home_kit_color': '',
  'away_kit_color': '',
  'events': events,
  'lineups': lineups,
  'players': players,
};

/// Поля витрины выбора игрока, которых у набора нет, — все пустые.
///
/// Контракт с этапа 5 недели 8 несёт их в КАЖДОЙ строке прайс-листа, поэтому
/// без них ответ заглушки не разбирается вовсе, и тест падает не там, где
/// сломался. Пусто, а не нули: ноль в очках означает «сыграл и ничего не
/// заработал», а пустой статус — «сведений нет», и нули врали бы ровно про
/// то, ради чего эти поля добавлены.
const Map<String, Object?> emptyPriceShowcase = {
  'season_stats': null,
  'points': null,
  'form': <int?>[],
  'form_round_numbers': <int>[],
  'form_average': null,
  'ownership': null,
  'availability': null,
};

/// Тур фэнтези-серии — форма, в которой его отдают «Моя команда», серия и очки.
///
/// Общим строителем, а не копией в каждом файле тестов: за неделю 10 в тур
/// добавились пары клубов, и до этого строителя два поля контракта стоили
/// девятнадцати правок в восьми файлах (находка этапов 1 и 2). Следующее поле
/// тура правится здесь и больше нигде.
///
/// Значения по умолчанию — «подведённый тур без матчей»: именно он нужен
/// тестам, которые тур не проверяют вовсе, а без него не разбирают ответ.
Map<String, Object?> fantasyRound({
  int id = 78,
  int round = 25,
  String deadlineAt = '2026-09-08T12:00:00.000Z',
  String status = 'final',
  List<Map<String, Object?>> fixtures = const [],
}) => {
  'id': id,
  'round': round,
  'deadline_at': deadlineAt,
  'status': status,
  'fixtures': fixtures,
};

/// Серия фэнтези — форма, в которой её отдаёт `/fantasy/series/current/`.
///
/// Общим строителем по той же причине, что и [fantasyRound]: семь файлов
/// тестов держали одну и ту же карточку серии своей копией, и поле `phases`,
/// добавленное неделей 12, стоило бы семи одинаковых правок. Следующее поле
/// серии правится здесь и больше нигде.
///
/// Значения по умолчанию — «серия без Wildcard, без травм и с одним
/// подведённым туром»: именно она нужна тестам, которые серию не проверяют, а
/// без неё не разбирают ответ.
Map<String, Object?> fantasySeries({
  bool wildcardAvailable = false,
  bool injuriesSupported = false,
  Map<String, Object?>? currentRound,
  List<Map<String, Object?>>? rounds,
  List<Map<String, Object?>> phases = const [],
}) => {
  'id': 1,
  'name': 'Күзгі сериясы',
  'name_ru': 'Осенняя серия',
  'season': 2026,
  'start_round': 23,
  'end_round': 30,
  'budget': '100.0',
  'wildcard_available': wildcardAvailable,
  'injuries_supported': injuriesSupported,
  'current_round': currentRound,
  'rounds': rounds ?? [fantasyRound()],
  'phases': phases,
};

/// Фаза рейтинга: имя и её края номерами туров (неделя 12).
Map<String, Object?> fantasyPhase({
  required int id,
  required String name,
  required int firstRound,
  required int lastRound,
}) => {
  'id': id,
  'name': name,
  'name_ru': name,
  'first_round': firstRound,
  'last_round': lastRound,
};

/// Пара клубов в туре: кто дома, кто в гостях.
///
/// Клубы идентификаторами, как их и отдаёт бэкенд (решение kickoff этапа 1
/// недели 10): названия клиент берёт из справочника, а не из тура.
Map<String, Object?> roundFixture({
  required int id,
  required int home,
  required int away,
  int? homeDifficulty,
  int? awayDifficulty,
}) => {
  'id': id,
  'home': home,
  'away': away,
  'home_difficulty': homeDifficulty,
  'away_difficulty': awayDifficulty,
};

/// Строка состава: игрок, его место и повязка.
///
/// `club` по умолчанию `null` — «справочник оставил игрока без клуба»: это
/// законное состояние контракта, и тестам, которые о клубе не спрашивают,
/// довольно его.
Map<String, Object?> squadRow(
  int id, {
  required String position,
  required bool starter,
  Map<String, Object?>? club,
  int? benchOrder,
  bool captain = false,
  bool viceCaptain = false,
  String firstName = 'Ойыншы',
  String lastName = 'Нөмір',
  String photoUrlAvatar = '',
}) => {
  'player': {
    'id': id,
    'name': '$firstName $lastName$id',
    'first_name': firstName,
    'last_name': '$lastName$id',
    'photo_url_avatar': photoUrlAvatar,
    'position': position,
    'name_kk': '',
    'name_en': '',
  },
  'club': club,
  'is_starter': starter,
  'bench_order': benchOrder,
  'is_captain': captain,
  'is_vice_captain': viceCaptain,
};

/// Уровень аккаунта в ответе профиля.
///
/// По умолчанию — не крайняя ступень: у крайних своё поведение (у верхней нет
/// следующего порога), и фикстура, стоящая на краю, проверяла бы частный
/// случай вместо обычного.
/// Три языка по умолчанию совпадают: экрану чаще важно само наличие подписи, а
/// не её перевод. Тест про смену языка задаёт [nameRu] и [nameEn] явно.
Map<String, Object?> accountLevel({
  int level = 2,
  String name = 'Негізгі құрам',
  String? nameRu,
  String? nameEn,
  int pointsFrom = 40,
  int? nextPointsFrom = 120,
  int totalPoints = 47,
}) => {
  // `name` сервер отдаёт уже на языке запроса; три поля рядом — то, из чего
  // профиль выбирает сам, потому что не перезапрашивается при смене языка.
  'level': level,
  'name': name,
  'name_kk': name,
  'name_ru': nameRu ?? name,
  'name_en': nameEn ?? name,
  'points_from': pointsFrom,
  'next_points_from': nextPointsFrom,
  'total_points': totalPoints,
};

/// Профиль `/api/v1/me/`.
///
/// Один строитель на все экраны, читающие профиль: до недели 12 фикстура была
/// переписана в четырёх файлах, и поле, добавленное в контракт, пришлось бы
/// дописывать в каждый — а забытый файл падал бы на разборе ответа.
///
/// Уровень по умолчанию есть: шкала заполняется `setup_fantasy_levels`, и
/// `null` — состояние свежей базы, а не обычный ответ. Тесту, которому нужен
/// профиль без уровня, достаточно `{...me(), 'level': null}`.
Map<String, Object?> me({
  int? favoriteTeam,
  String phone = '+77010000002',
  String? displayName = 'Ерасыл',
  Map<String, Object?>? level,
}) => {
  'id': 1,
  'phone': phone,
  'email': '',
  'display_name': displayName,
  'favorite_team': favoriteTeam,
  'language': 'kk',
  'level': level ?? accountLevel(),
};
