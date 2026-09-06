/// Поверхность, с которой человек поделился (§9, событие `invite_shared`).
enum ShareSurface {
  /// Карточка состава.
  squad('squad'),

  /// Карточка итога тура.
  round('round'),

  /// Приглашение в мини-лигу.
  league('league');

  const ShareSurface(this.parameter);

  /// Значение параметра события.
  final String parameter;
}

/// Откуда человек попал в мини-лигу (§9, событие `league_joined`).
enum LeagueJoinSource {
  /// Код введён руками.
  code('code'),

  /// Переход по ссылке-приглашению.
  link('link');

  const LeagueJoinSource(this.parameter);

  /// Значение параметра события.
  ///
  /// Поле названо не `code`: у перечисления есть значение с таким именем, и
  /// одно затёрло бы другое.
  final String parameter;
}

/// Событие аналитики §9 — имя и параметры одним значением.
///
/// Имена и параметры собраны здесь нарочно, а не пишутся по месту: §9
/// перечисляет пятнадцать событий поимённо, и строковые литералы, разбросанные
/// по экранам, разъехались бы с этим списком на первой же правке — причём
/// молча, потому что опечатка в имени события не ломает ничего, кроме отчёта,
/// который смотрят раз в неделю. Экран зовёт именованный конструктор, и лишнее
/// событие требует правки этого файла.
///
/// Персональных данных в параметрах нет и быть не может: телефон, код входа и
/// токены не уезжают в аналитику по той же причине, по которой их вырезает из
/// событий Sentry `backend/config/sentry.py`, — сервис живёт за пределами РК,
/// а проект стоит на VPS в Казахстане ради обратного (§7). Поэтому же нигде не
/// зовётся `setUserId`: связка «событие ↔ аккаунт» туда не уезжает (решение 3
/// kickoff этапа 9).
class AnalyticsEvent {
  const AnalyticsEvent._(this.name, [this.parameters = const {}]);

  /// Приложение открыто.
  factory AnalyticsEvent.appOpen({required bool isAuthenticated}) =>
      AnalyticsEvent._('app_open', {
        'is_authenticated': _flag(isAuthenticated),
      });

  /// Первый запуск пройден: язык выбран или предложение закрыто (§3.1).
  factory AnalyticsEvent.onboardingCompleted({required String language}) =>
      AnalyticsEvent._('onboarding_completed', {'language': language});

  /// Язык интерфейса выбран человеком.
  factory AnalyticsEvent.languageSelected({required String language}) =>
      AnalyticsEvent._('language_selected', {'language': language});

  /// Аккаунт заведён — первый вход на этом устройстве.
  factory AnalyticsEvent.registrationCompleted() =>
      const AnalyticsEvent._('registration_completed');

  /// Команда фэнтези заведена — сборка состава началась.
  factory AnalyticsEvent.squadCreated() =>
      const AnalyticsEvent._('squad_created');

  /// Состав сохранён.
  factory AnalyticsEvent.squadSaved({
    required int? round,
    required bool isFirst,
  }) => AnalyticsEvent._('squad_saved', {
    'round': ?round,
    'is_first': _flag(isFirst),
  });

  /// Трансферы сделаны: [transfers] замен ценой [cost] очков.
  factory AnalyticsEvent.transferMade({
    required int? round,
    required int transfers,
    required int cost,
  }) => AnalyticsEvent._('transfer_made', {
    'round': ?round,
    'transfers': transfers,
    'cost': cost,
  });

  /// Капитан сменён.
  factory AnalyticsEvent.captainChanged({required int? round}) =>
      AnalyticsEvent._('captain_changed', {
        'round': ?round,
      });

  /// Фишка [chip] включена (§4.1).
  factory AnalyticsEvent.chipUsed({
    required String chip,
    required int? round,
  }) => AnalyticsEvent._('chip_used', {
    'chip': chip,
    'round': ?round,
  });

  /// Мини-лига создана.
  factory AnalyticsEvent.leagueCreated() =>
      const AnalyticsEvent._('league_created');

  /// Человек вступил в мини-лигу.
  factory AnalyticsEvent.leagueJoined({required LeagueJoinSource via}) =>
      AnalyticsEvent._('league_joined', {'via': via.parameter});

  /// Человек поделился — составом, итогом тура или приглашением в лигу.
  factory AnalyticsEvent.inviteShared({required ShareSurface surface}) =>
      AnalyticsEvent._('invite_shared', {'surface': surface.parameter});

  /// Открыт экран очков тура: своей команды или чужой из таблицы лиги.
  ///
  /// Тура в параметрах нет нарочно: в момент открытия он ещё не известен —
  /// серия приезжает асинхронно, и тур по умолчанию берётся из неё
  /// (`points_screen.dart`, поле `_selected`). Ждать его значило бы считать
  /// открытым не экран, а удавшуюся загрузку, то есть терять из воронки всех,
  /// у кого не было сети.
  factory AnalyticsEvent.pointsScreenOpened({required bool isOwn}) =>
      AnalyticsEvent._('points_screen_opened', {'is_own': _flag(isOwn)});

  /// Пуш доехал до приложения (R11 — событие видно только из пуш-слоя).
  factory AnalyticsEvent.pushReceived({required String category}) =>
      AnalyticsEvent._('push_received', {'category': category});

  /// По пушу нажали.
  factory AnalyticsEvent.pushOpened({required String category}) =>
      AnalyticsEvent._('push_opened', {'category': category});

  /// Имя события — ровно то, что перечисляет §9.
  final String name;

  /// Параметры события.
  ///
  /// Значения только строки и числа: `bool` Firebase не принимает вовсе
  /// (`firebase_analytics/src/firebase_analytics.dart:1402` роняет assert), а
  /// строка вместо числа у флага ещё и полезнее — строковый параметр
  /// становится в консоли измерением, по которому воронку можно разложить,
  /// числовой же считается метрикой и группировать по нему нечем.
  final Map<String, Object> parameters;

  static String _flag(bool value) => value ? 'true' : 'false';
}
