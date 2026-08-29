/// Адреса экранов.
///
/// Строками роуты не пишутся: на неделе 7 из пуша придёт диплинк, и путь
/// должен быть один и тот же в навигации и в разборе ссылки.
abstract final class AppRoutes {
  /// Фэнтези — первый таб (§8), экран появится на неделе 6.
  static const fantasy = '/fantasy';

  /// Матчи.
  static const matches = '/matches';

  /// Турнирная таблица.
  static const standings = '/standings';

  /// Приватные лиги, неделя 6.
  static const leagues = '/leagues';

  /// Профиль: пока — язык интерфейса.
  static const profile = '/profile';

  /// Проба казахских глифов; открывается из профиля.
  static const glyphProbe = '/profile/glyphs';

  /// Шаблон адреса клуба для роутера.
  ///
  /// Клуб живёт вне веток нижней навигации: его открывают и из таблицы, и с
  /// экрана матча (этап 7), и диплинком из пуша (неделя 7) — один адрес на
  /// всех вместо копии роута в каждой ветке.
  static const teamPattern = '/teams/:id';

  /// Адрес клуба.
  static String team(int id) => '/teams/$id';
}
