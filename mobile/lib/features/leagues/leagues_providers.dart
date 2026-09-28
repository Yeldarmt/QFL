import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/features/leagues/data/league_table.dart';
import 'package:qfl/features/leagues/data/leagues_repository.dart';

/// Сколько строк таблицы просить за раз.
///
/// Двадцать — страница сервера по умолчанию (`config/pagination.py`,
/// `default_limit`). Просить больше можно (предел сотня), но незачем: экран
/// телефона показывает десяток строк, а каждая страница стоит серверу
/// сортировки всей лиги.
const leagueTablePageSize = 20;

/// Репозиторий лиг.
final leaguesRepositoryProvider = Provider<LeaguesRepository>(
  (ref) => LeaguesRepository(api: ref.watch(apiProvider)),
);

/// Мои лиги; `null` — команды в этой серии ещё нет (§4.4).
///
/// Зависит от сессии, как и «моя команда»: лиги принадлежат вошедшему, и без
/// этой зависимости список пережил бы выход и вход другим номером.
final myLeaguesProvider =
    AsyncNotifierProvider<MyLeaguesController, List<League>?>(
      MyLeaguesController.new,
      retry: noAutomaticRetry,
    );

/// Список лиг, создание мини-лиги и вступление по коду.
///
/// Логика здесь, а не в виджете (§11).
class MyLeaguesController extends AsyncNotifier<List<League>?> {
  @override
  Future<List<League>?> build() async {
    if (!ref.watch(sessionProvider)) return null;
    return ref.read(leaguesRepositoryProvider).fetchLeagues();
  }

  /// Перечитывает список с сервера.
  Future<void> refresh() async {
    state = await AsyncValue.guard(
      () => ref.read(leaguesRepositoryProvider).fetchLeagues(),
    );
  }

  /// Заводит мини-лигу с именем [name] и возвращает её — уже с кодом.
  ///
  /// Ответ дописывается в список, а не перечитывается вторым запросом: `POST`
  /// возвращает ту же карточку лиги, что и список (`leagues.card_of` на стороне
  /// сервера — тем же путём, каким собирается список), то есть перечитывание
  /// стоило бы запроса и мигания экрана ради тех же данных.
  ///
  /// Отказ не глотает и в состояние не кладёт: форма создания показывает его
  /// рядом с полем и остаётся открытой, а `AsyncError` подменил бы весь список
  /// сообщением об ошибке — вместе с уже набранным именем.
  Future<League> createLeague(String name) async {
    final league = await ref.read(leaguesRepositoryProvider).createLeague(name);
    ref.read(analyticsProvider).send(AnalyticsEvent.leagueCreated());
    _add(league);
    return league;
  }

  /// Вступает в мини-лигу по коду [code] и возвращает её.
  ///
  /// Повторное вступление сервер считает безразличным и отвечает той же лигой
  /// (`views.py:409-413`), поэтому дважды нажатая ссылка приглашения не даёт ни
  /// отказа, ни второй строки в списке — за это отвечает [_add].
  ///
  /// [via] говорит, ссылкой человек пришёл или набрал код руками. Знает это
  /// только экран (ссылка подставляет код параметром), а спрашивается оно
  /// ради §3.2: мессенджеры объявлены каналом роста, и «приглашение отправили
  /// → по нему вступили» — единственная пара событий, которой это проверяется.
  Future<League> joinLeague(
    String code, {
    required LeagueJoinSource via,
  }) async {
    final league = await ref.read(leaguesRepositoryProvider).joinLeague(code);
    ref.read(analyticsProvider).send(AnalyticsEvent.leagueJoined(via: via));
    _add(league);
    return league;
  }

  /// Дописывает лигу в список, заменяя ту же, если она там уже есть.
  void _add(League league) {
    if (!ref.mounted) return;
    final known = state.value ?? const <League>[];
    state = AsyncData([
      ...known.where((row) => row.id != league.id),
      league,
    ]);
  }
}

/// Что именно грузит таблица: лига и фаза рейтинга (`null` — вся серия).
///
/// Ключом семейства идёт пара, а не одна лига: страницы, дочитанные под одной
/// фазой, к другой не относятся, и общее состояние листания склеило бы две
/// разные таблицы в одну. Переключение фазы туда-обратно при этом бесплатно —
/// у каждой свой экземпляр с уже загруженной первой страницей.
typedef LeagueTableQuery = ({int league, int? phase});

/// Таблица одной лиги с листанием по смещению (§4.4).
// Тип семейства (`AsyncNotifierProviderFamily`) из `flutter_riverpod` не
// экспортируется, поэтому написать его слева нельзя — параметры заданы справа.
// ignore: specify_nonobvious_property_types
final leagueTableProvider =
    AsyncNotifierProvider.family<
      LeagueTableController,
      LeagueTable,
      LeagueTableQuery
    >(LeagueTableController.new, retry: noAutomaticRetry);

/// Загрузка таблицы лиги страницами.
class LeagueTableController extends AsyncNotifier<LeagueTable> {
  /// Создаёт загрузку таблицы по запросу [query].
  LeagueTableController(this.query);

  /// Лига и фаза, чью таблицу грузит этот экземпляр.
  final LeagueTableQuery query;

  @override
  Future<LeagueTable> build() {
    // Та же подписка, что у `myLeaguesProvider` выше, и по той же причине:
    // семейство keep-alive, и без неё таблица приватной лиги предыдущего
    // пользователя дожила бы до следующего входа — а состав участников
    // мини-лиги виден только её участникам.
    if (!ref.watch(sessionProvider)) {
      return Future.error(const ApiBadStatus(statusCode: 401));
    }
    return _page(const LeagueTable(rows: [], count: 0, requested: 0));
  }

  /// Перечитывает таблицу с первой страницы.
  ///
  /// Дочитанные страницы сбрасываются намеренно: после пересчёта места
  /// изменились, и дописать к прежнему хвосту новую первую страницу значило бы
  /// склеить два разных состояния таблицы в одно.
  Future<void> refresh() async {
    state = await AsyncValue.guard(
      () => _page(const LeagueTable(rows: [], count: 0, requested: 0)),
    );
  }

  /// Дочитывает следующую страницу.
  ///
  /// Повторный вызов, пока страница в полёте, не делает ничего: подгрузку зовёт
  /// прокрутка, и на одном жесте она срабатывает несколько раз.
  Future<void> loadMore() async {
    final table = state.value;
    if (table == null || !table.hasMore || table.isLoadingMore) return;

    state = AsyncData(table.loading());
    state = await AsyncValue.guard(() => _page(table));
  }

  Future<LeagueTable> _page(LeagueTable table) async {
    final page = await ref
        .read(leaguesRepositoryProvider)
        .fetchStandings(
          query.league,
          limit: leagueTablePageSize,
          offset: table.requested,
          phase: query.phase,
        );
    return table.append(
      page.results,
      count: page.count,
      requested: table.requested + leagueTablePageSize,
    );
  }
}
