import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/money/money.dart';

/// Игроков одного клуба в составе — не больше (§4.1).
///
/// Повторяет `backend/apps/fantasy/lineup.py:59` (`MAX_PLAYERS_PER_CLUB`) — тот
/// же осознанный дубль правила, что и схема состава в `SquadDraft`: §11
/// разрешает его как подсказку, а не как источник истины. Четвёртого игрока
/// клуба экран не даёт выбрать, и человек узнаёт о лимите до сохранения, а не
/// отказом `club_limit` после.
const int maxPlayersPerClub = 3;

/// Прайс-лист серии, разложенный по игрокам.
///
/// Нужен там, где считаются деньги и клубы: цена в составе не хранится
/// (`SquadPlayer` её не несёт — она принадлежит серии, а не игроку), поэтому
/// «сколько стоит собранный состав» и «сколько игроков этого клуба уже взято»
/// отвечаются соединением состава с прайс-листом.
///
/// Амплуа здесь тоже своё, а не из `PlayerShort`: серия замораживает позицию
/// вместе с ценой (`PlayerPriceSerializer`), и схему §4.1 бэкенд проверяет по
/// замороженной. Возьми клиент справочную — состав, собранный по одному
/// правилу, отклонялся бы по другому.
@immutable
class PriceCatalog {
  const PriceCatalog._(this._byPlayer);

  /// Каталог из прайс-листа серии.
  factory PriceCatalog.of(Iterable<PlayerPrice> prices) => PriceCatalog._({
    for (final price in prices) price.player.id: price,
  });

  /// Пустой каталог: прайс-лист ещё не загружен.
  static const empty = PriceCatalog._({});

  final Map<int, PlayerPrice> _byPlayer;

  /// Строка прайс-листа игрока; `null` — в этой серии его нет.
  PlayerPrice? operator [](int playerId) => _byPlayer[playerId];

  /// Каталог пуст — считать по нему нечего.
  bool get isEmpty => _byPlayer.isEmpty;

  /// Сколько стоит набор [playerIds]; `null` — кого-то из них в каталоге нет.
  ///
  /// Не ноль за неизвестного: неизвестная цена делает неверной всю сумму, а
  /// показанный из-за неё бюджет человек прочтёт как разрешение купить того,
  /// на кого денег нет. Пусть лучше экран покажет остаток, посчитанный
  /// сервером, чем своё число, собранное из дыр.
  Money? spentOn(Iterable<int> playerIds) {
    var total = Money.zero;
    for (final id in playerIds) {
      final price = _byPlayer[id];
      if (price == null) return null;
      total += Money.parse(price.price);
    }
    return total;
  }

  /// Сколько игроков клуба [clubId] среди [playerIds].
  ///
  /// Игрок без клуба (`club: null` — клуб выбыл из турнира) в лимит не
  /// попадает: считать их всех «одним клубом» значило бы запретить четвёртого
  /// там, где бэкенд его примет.
  int fromClub(Iterable<int> playerIds, int? clubId) {
    if (clubId == null) return 0;
    return playerIds.where((id) => _byPlayer[id]?.club?.id == clubId).length;
  }
}

/// Почему игрока нельзя взять в состав.
///
/// Клиентский дубль правил §4.1 «для UX» (§11): недоступный игрок виден в
/// списке недоступным, с причиной, а не исчезает из него — глядя на цены тех,
/// кого не может взять, человек понимает, кого надо продать. Источник истины
/// прежний: сервер отклонит состав кодами `budget_exceeded` и `club_limit`.
enum PickRefusal {
  /// Он уже в составе.
  alreadyPicked,

  /// Мест этого амплуа в составе больше нет (§4.1: 2-5-5-3).
  positionFull,

  /// На него не хватает бюджета.
  budget,

  /// Из его клуба уже взяты трое.
  clubLimit,
}

/// Почему [incoming] нельзя добавить к набору [squad]; `null` — можно.
///
/// [squad] — набор ПОСЛЕ ухода того, кого заменяют: замена и добавление
/// проверяются одним правилом, и вычитать выбывающего внутри значило бы
/// завести здесь второй смысл у одного параметра.
///
/// [quotaLeft] — сколько мест этого амплуа ещё свободно.
///
/// [budget] — бюджет серии; `null` — он ещё не загружен, и по деньгам экран не
/// отказывает: запретить покупку, не зная бюджета, значило бы соврать в ту
/// сторону, которая дороже, — человек не взял бы игрока, на которого хватает.
PickRefusal? refuseToPick({
  required PlayerPrice incoming,
  required Set<int> squad,
  required PriceCatalog catalog,
  required Money? budget,
  required int quotaLeft,
}) {
  if (squad.contains(incoming.player.id)) return PickRefusal.alreadyPicked;
  if (quotaLeft <= 0) return PickRefusal.positionFull;
  if (catalog.fromClub(squad, incoming.club?.id) >= maxPlayersPerClub) {
    return PickRefusal.clubLimit;
  }
  final spent = catalog.spentOn(squad);
  // Цену неизвестного набора экран не считает вовсе, поэтому и запретить по
  // ней не может: бюджет проверит сервер.
  if (budget != null &&
      spent != null &&
      spent + Money.parse(incoming.price) > budget) {
    return PickRefusal.budget;
  }
  return null;
}
