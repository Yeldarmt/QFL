import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/football/positions.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';

/// Стартовая одиннадцатка, которую экран расставляет сам, собрав пятнадцать.
///
/// 1-4-4-2 — законная схема §4.1 (вратарь один, защитников не меньше трёх,
/// нападающий есть) и самая обычная в футболе. Выбор за пользователя здесь
/// неизбежен: сервер принимает только готовый состав с разделением на старт и
/// скамейку, а пятнадцать выбранных игроков такого разделения не несут.
/// Расстановка не окончательна — перестановки этапа 4b на месте.
const defaultFormation = <PositionEnum, int>{
  PositionEnum.gk: 1,
  PositionEnum.def: 4,
  PositionEnum.mid: 4,
  PositionEnum.fwd: 2,
};

/// Состав в сборе: от нуля до пятнадцати выбранных игроков (§4.1).
///
/// Отдельная модель, а не «неполный `SquadDraft`»: у собираемого состава нет
/// ни старта, ни скамейки, ни повязок — есть только места по амплуа (2-5-5-3)
/// и деньги. Правила §4.1 и мест, и денег, и лимита клубов проверяются здесь,
/// а не в виджете (§11), и здесь же — единственный переход к правке: когда
/// пятнадцатый выбран, состав расставляется схемой по умолчанию и дальше живёт
/// как `SquadDraft`.
///
/// Цены хранятся вместе с игроками (`PlayerPrice`), а не ищутся в каталоге:
/// собираемый состав — это ровно строки прайс-листа, которые человек выбрал.
@immutable
class SquadAssembly {
  const SquadAssembly._(this.picks);

  /// Пустой состав: с него начинает каждый новый пользователь.
  const SquadAssembly.empty() : picks = const [];

  /// Выбранные игроки в порядке выбора.
  final List<PlayerPrice> picks;

  /// Кого уже взяли.
  Set<int> get playerIds => {for (final pick in picks) pick.player.id};

  /// Сколько игроков выбрано.
  int get filled => picks.length;

  /// Состав собран — дальше его расставляют и сохраняют.
  bool get isFull => filled == squadSize;

  /// Ни одного игрока ещё не выбрано.
  bool get isEmpty => picks.isEmpty;

  /// Сколько стоят выбранные.
  Money get spent => picks.map((pick) => Money.parse(pick.price)).sum();

  /// Сколько осталось от бюджета серии [budget].
  Money remaining(Money budget) => budget - spent;

  /// Выбранные на линию [position] — в порядке выбора.
  List<PlayerPrice> of(PositionEnum position) =>
      picks.where((pick) => pick.position == position).toList();

  /// Сколько мест амплуа [position] ещё свободно (§4.1: 2-5-5-3).
  int quotaLeftOf(PositionEnum position) =>
      _quotaOf(position) - of(position).length;

  /// Почему [incoming] нельзя взять; `null` — можно.
  PickRefusal? refuse(PlayerPrice incoming, {required Money? budget}) =>
      refuseToPick(
        incoming: incoming,
        squad: playerIds,
        catalog: PriceCatalog.of(picks),
        budget: budget,
        quotaLeft: quotaLeftOf(incoming.position),
      );

  /// Добавляет [incoming]; отказ по правилам §4.1 возвращает состав как есть.
  ///
  /// Проверка повторяется здесь, а не остаётся на совести экрана: место, где
  /// правило живёт, и место, где оно применяется, обязаны совпасть — иначе
  /// второй способ добавить игрока (а он появится: подсказка, автосбор,
  /// восстановление черновика) обойдёт лимит клубов молча.
  SquadAssembly add(PlayerPrice incoming, {required Money? budget}) =>
      refuse(incoming, budget: budget) != null
      ? this
      : SquadAssembly._([...picks, incoming]);

  /// Убирает игрока [playerId] из набора.
  SquadAssembly remove(int playerId) => SquadAssembly._([
    for (final pick in picks)
      if (pick.player.id != playerId) pick,
  ]);

  /// Расставляет собранных: схема по умолчанию, остальные — на скамейку.
  ///
  /// Зовётся, когда [isFull]; на неполном наборе вернёт неполный старт, и это
  /// не защита, а отсутствие второго смысла: расставлять недособранное некуда.
  ///
  /// В старт идут дорогие: цена в фэнтези — оценка игрока, и человек, собравший
  /// команду, ждёт увидеть в старте тех, на кого потратился. Порядок скамейки —
  /// полевые вперёд, вратарь последним: он выйдет только вместо вратаря
  /// (`lineup._autosubs` пропускает замену, ломающую схему), и первым местом в
  /// очереди он занимал бы очередь у тех, кто может выйти вместо любого.
  List<SquadPlayer> arrange() {
    final starters = <PlayerPrice>[];
    final outfield = <PlayerPrice>[];
    final goalkeepers = <PlayerPrice>[];
    for (final position in positionOrder) {
      final line = of(position)
        ..sort((a, b) => Money.parse(b.price).compareTo(Money.parse(a.price)));
      final inStart = defaultFormation[position] ?? 0;
      starters.addAll(line.take(inStart));
      final benched = line.skip(inStart);
      if (position == PositionEnum.gk) {
        goalkeepers.addAll(benched);
      } else {
        outfield.addAll(benched);
      }
    }
    final bench = [...outfield, ...goalkeepers];

    return [
      for (final pick in starters) _row(pick, isStarter: true),
      for (final (index, pick) in bench.indexed)
        _row(pick, isStarter: false, benchOrder: index + 1),
    ];
  }

  int _quotaOf(PositionEnum position) {
    for (final (scheme, count) in squadScheme) {
      if (scheme == position) return count;
    }
    // Амплуа, которого в схеме §4.1 нет, мест не имеет: незнакомого клиенту
    // кода (`$unknown`) состав не примет и сервер.
    return 0;
  }

  static SquadPlayer _row(
    PlayerPrice pick, {
    required bool isStarter,
    int? benchOrder,
  }) => SquadPlayer(
    player: pick.player,
    // Клуб — тот же, что в строке прайс-листа: он уже заморожен серией, и по
    // нему же считается лимит «три из одного клуба» (§4.1).
    club: pick.club,
    isStarter: isStarter,
    benchOrder: benchOrder,
    // Повязок у собранного состава нет: кому удвоятся очки, выбирает человек,
    // и назначить капитана за него значило бы решить за него главное решение
    // тура. Пока их нет, состав не сохраняется — `SquadDraft.problem`.
    isCaptain: false,
    isViceCaptain: false,
  );
}
