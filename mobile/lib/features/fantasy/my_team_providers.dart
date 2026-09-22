import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/analytics/analytics_event.dart';
import 'package:qfl/core/analytics/analytics_providers.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/api/api_providers.dart';
import 'package:qfl/core/api/retry_policy.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/features/catalog/catalog_providers.dart';
import 'package:qfl/features/fantasy/data/my_team_repository.dart';
import 'package:qfl/features/fantasy/data/player_calendar.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/price_list_providers.dart';

/// Репозиторий моей команды.
final myTeamRepositoryProvider = Provider<MyTeamRepository>(
  (ref) => MyTeamRepository(api: ref.watch(apiProvider)),
);

/// Моя команда в текущей серии; `null` — команда ещё не заведена (§4.1).
///
/// Без `CacheFirstLoad`, в отличие от таблицы и матчей: состав — состояние,
/// которое пользователь сам меняет, и показывать его из кеша нельзя
/// (обоснование — в `MyTeamRepository`).
final myTeamProvider = AsyncNotifierProvider<MyTeamController, MyTeam?>(
  MyTeamController.new,
  retry: noAutomaticRetry,
);

/// Соперники клубов в открытом туре моей команды.
///
/// Провайдером, а не разбором в двух виджетах: соперник нужен и полю на
/// экране, и карточке шеринга — она рисуется тем же `SquadSlot`, — и второй
/// разбор тех же пар разошёлся бы с первым ровно в сдвоенном туре, то есть
/// там, где ошибку заметят.
///
/// Справочник клубов здесь единственный источник названий: пары тура приходят
/// идентификаторами (контракт этапа 1 недели 10). Пока справочник едет,
/// соперников нет ни у кого — и карточка обходится без строки, а не показывает
/// пустую скобку. Подписка на `teamsProvider` его же и запускает: до этой
/// недели список клубов на «Моей команде» никто не спрашивал.
final roundOpponentsProvider = Provider<RoundOpponents>((ref) {
  final fixtures = ref.watch(myTeamProvider).value?.round?.fixtures;
  if (fixtures == null) return RoundOpponents.empty;
  return RoundOpponents.of(
    fixtures: fixtures,
    clubs: ref.watch(teamsProvider).value?.value ?? const <Team>[],
  );
});

/// Календарь игрока панели: форма по турам с соперниками и ближайшие матчи.
///
/// Семейством по игроку, а не полем панели: собирается он из трёх ответов
/// (серия с турами, справочник клубов, прайс-лист), и собирать их в виджете
/// значило бы завести бизнес-логику в нём (§11).
///
/// Без `autoDispose`, как `pricesProvider` и остальные семейства фичи: ключ
/// остаётся на каждого просмотренного в панели игрока до конца сеанса. Это
/// осознанно и дёшево — календарь считается из уже загруженных ответов и
/// хранит два коротких списка, — но семейство себя НЕ чистит, и городить
/// исключение из конвенции ради двух списков не стоит.
///
/// Клуб берётся из ключа, а не из справочника игрока: в составе он
/// замороженный, серии (`SquadPlayer.club`), и прошлые туры игрок играл за
/// него.
// Тип семейства (`ProviderFamily`) параметризован иначе, чем сам провайдер, и
// написанный слева он превращает результат в `dynamic` — параметры заданы
// справа, как у `pricesProvider`.
// ignore: specify_nonobvious_property_types
final playerCalendarProvider =
    Provider.family<PlayerCalendar, PlayerCalendarKey>((ref, key) {
      final series = ref.watch(fantasySeriesProvider).value?.value;
      if (series == null) return PlayerCalendar.empty;

      return PlayerCalendar.of(
        rounds: series.rounds,
        clubs: ref.watch(teamsProvider).value?.value ?? const <Team>[],
        clubId: key.clubId,
        price: ref.watch(priceCatalogProvider)[key.playerId],
        // Открытый тур берётся у СЕРИИ, а не у моей команды: туром команды
        // может быть унаследованный прошлый, и «ближайшие» тогда начались бы
        // с того, который уже сыгран.
        currentRound: series.currentRound?.round,
      );
    });

/// Кого показывает панель: игрок и его замороженный клуб.
///
/// Отдельным типом, а не парой чисел: ключ семейства сравнивается по
/// значению, и запись из двух `int?` в этом месте читалась бы как координаты.
@immutable
class PlayerCalendarKey {
  /// Создаёт ключ календаря.
  const PlayerCalendarKey({required this.playerId, required this.clubId});

  /// Игрок, чью форму показывает панель.
  final int playerId;

  /// Его клуб в этой серии; `null` — справочник оставил игрока без клуба.
  final int? clubId;

  @override
  bool operator ==(Object other) =>
      other is PlayerCalendarKey &&
      other.playerId == playerId &&
      other.clubId == clubId;

  @override
  int get hashCode => Object.hash(playerId, clubId);
}

/// Загрузка и заведение команды. Логика здесь, а не в виджете (§11).
class MyTeamController extends AsyncNotifier<MyTeam?> {
  @override
  Future<MyTeam?> build() async {
    // Команда принадлежит вошедшему, поэтому провайдер зависит от сессии, а не
    // только от репозитория. Без этой зависимости команда пережила бы и выход,
    // и вход другим номером: провайдер живёт всё время работы приложения, и
    // следующий пользователь увидел бы чужую — а с этапа 4b ещё и правил бы её,
    // отправляя чужой состав в СВОЮ команду (её сервер берёт от токена).
    if (!ref.watch(sessionProvider)) return null;
    return ref.read(myTeamRepositoryProvider).fetchMyTeam();
  }

  /// Перечитывает команду с сервера.
  Future<void> refresh() async {
    state = await AsyncValue.guard(
      () => ref.read(myTeamRepositoryProvider).fetchMyTeam(),
    );
  }

  /// Заводит команду с именем [name].
  ///
  /// Ошибку не глотает и в состояние провайдера не кладёт: форма показывает её
  /// рядом с полем ввода и остаётся открытой, а `AsyncError` подменил бы весь
  /// экран сообщением об ошибке — вместе с уже набранным именем.
  Future<void> createTeam(String name) async {
    final team = await ref.read(myTeamRepositoryProvider).createTeam(name);
    // Команда заведена — сборка состава началась. Именно эта ступень воронки
    // §9 («собран состав») и проваливается чаще прочих, а разница между этим
    // событием и `squad_saved` — ровно те, кто не довёл пятнадцать игроков до
    // конца. Событие уходит после ответа сервера, а не по нажатию кнопки:
    // имя команды он может и отклонить.
    ref.read(analyticsProvider).send(AnalyticsEvent.squadCreated());
    if (ref.mounted) state = AsyncData(team);
  }

  /// Меняет эмблему команды на [symbol] и [color].
  ///
  /// Ответ кладётся в состояние, как у фишки: `PATCH` возвращает ту же «Мою
  /// команду», что и `GET`, — перечитывать её вторым запросом нечем.
  ///
  /// Отказ не глотает: лист выбора остаётся открытым и показывает причину
  /// рядом с набором, а `AsyncError` подменил бы сообщением весь экран вместе
  /// с составом.
  Future<void> setEmblem(EmblemSymbolEnum symbol, EmblemColorEnum color) async {
    // Тело правки несёт и имя команды (почему — в репозитории), поэтому
    // команда обязана быть прочитана. Обычно она уже в состоянии; если
    // состояния нет — например, обновление осело отказом, пока лист открыт, —
    // читаем заново, а НЕ выходим молча: молчаливый выход лист принимает за
    // успех и показывает «эмблема сохранена», ничего не сохранив.
    final current =
        state.value ?? await ref.read(myTeamRepositoryProvider).fetchMyTeam();
    if (current == null) {
      // Команды в этой серии нет вовсе — ровно то, чем отвечает сервер на
      // правку несуществующей команды. Отказ уходит листу, который умеет
      // показать его подписью, а не тонет тихим `return`.
      throw const ApiNotFound();
    }

    final team = await ref
        .read(myTeamRepositoryProvider)
        .setEmblem(name: current.name, symbol: symbol, color: color);
    if (ref.mounted) state = AsyncData(team);
  }

  /// Включает фишку [chip] в открытом туре (§4.1).
  ///
  /// Ответ кладётся в состояние целиком, а не перечитывается вторым запросом:
  /// `POST /chip/` возвращает ту же «Мою команду», что и `GET`, — уже с новой
  /// фишкой и пересчитанным остатком бесплатных трансферов.
  ///
  /// Отказ не глотает: `chip_spent` и `chip_unavailable` показывает экран
  /// подписью кода, и подменять ими весь экран через `AsyncError` было бы
  /// потерей состава ради сообщения о фишке.
  Future<void> playChip(ChipEnum chip) async {
    final team = await ref.read(myTeamRepositoryProvider).playChip(chip);
    ref
        .read(analyticsProvider)
        .send(
          AnalyticsEvent.chipUsed(
            // `json` фишки, а не её имя в Dart: в отчёте оно должно совпадать
            // с кодом контракта, по которому фишку узнают на бэкенде.
            chip: chip.json ?? chip.name,
            round: team.round?.round,
          ),
        );
    if (ref.mounted) state = AsyncData(team);
  }

  /// Снимает фишку открытого тура (§4.1: до дедлайна её можно вернуть).
  Future<void> cancelChip() async {
    final team = await ref.read(myTeamRepositoryProvider).cancelChip();
    if (ref.mounted) state = AsyncData(team);
  }
}
