import 'package:flutter/foundation.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';

/// Сколько туров показывает панель в каждую сторону — как на снимке FPL
/// (`17.17.47.jpg`): три прошлых и три будущих.
///
/// Глубина, а не «вся серия»: панель открывается поверх поля, и список из
/// двадцати шести туров в ней пришлось бы прокручивать вместо того, чтобы
/// читать. Вся форма при этом не теряется — её рисует спарклайн рядом.
const playerCalendarDepth = 3;

/// Тур в календаре игрока: с кем играет клуб и что игрок за тур набрал.
@immutable
class CalendarRound {
  /// Создаёт тур календаря.
  const CalendarRound({
    required this.number,
    required this.opponents,
    this.points,
  });

  /// Номер тура в сезоне — тот же, что в подписи тура на остальных экранах.
  final int number;

  /// Соперники клуба в этом туре; пусто — матча нет или справочник не доехал.
  ///
  /// Списком по той же причине, что и на карточке места: сдвоенный тур выражен
  /// самим списком пар (контракт этапа 1 недели 10).
  final List<Opponent> opponents;

  /// Очки игрока за тур; `null` — тур не сыгран или игрок не выходил.
  ///
  /// Различать эти два случая календарь не берётся и не должен: `form` в
  /// контракте их не различает тоже, а ноль здесь означал бы «сыграл и ничего
  /// не заработал» — утверждение, которого никто не делал.
  final int? points;
}

/// Календарь игрока: прошедшие туры с очками и ближайшие матчи клуба.
///
/// Собирается из ДВУХ ответов, которые экран держит и так: номера туров формы
/// и сами очки приезжают строкой прайс-листа (`form_round_numbers` + `form`,
/// контракт этапа 1 недели 10), пары клубов — турами серии. Соединяются они
/// по номеру тура, а не по порядку в списках: прайс-лист и серия кешируются
/// порознь, и окно формы между двумя снимками сдвигается — именно поэтому
/// номера и уехали в строку.
///
/// Клуб — замороженный, из строки состава: игрок, сменивший клуб посреди
/// серии, играл прошлые туры за прежний, и подписывать их соперниками нового
/// значило бы соврать о его очках.
@immutable
class PlayerCalendar {
  const PlayerCalendar._({required this.form, required this.fixtures});

  /// Календарь игрока клуба [clubId] по строке прайс-листа [price].
  ///
  /// Пустые списки — законное состояние, а не сбой: прайс-лист или справочник
  /// клубов ещё не доехали, игрок в серии не значится, клуба у него нет вовсе
  /// (`SquadPlayer.club` — `null`), серия только началась и сыгранных туров
  /// нет. Панель в каждом из этих случаев говорит, что сведений нет, а не
  /// показывает пустой список с заголовком.
  factory PlayerCalendar.of({
    required List<FantasyRoundShort> rounds,
    required List<Team> clubs,
    required int? clubId,
    required PlayerPrice? price,
    required int? currentRound,
  }) {
    final byNumber = {for (final round in rounds) round.round: round};

    List<Opponent> opponentsIn(FantasyRoundShort? round) => round == null
        ? const []
        : RoundOpponents.of(
            fixtures: round.fixtures,
            clubs: clubs,
          ).of(clubId);

    final form = <CalendarRound>[];
    if (price != null) {
      // Номера и очки идут одним списком по индексам (контракт этапа 1), и
      // короче из двух здесь главный: разошедшиеся длины — это уже не «нет
      // тура», а расхождение снимков, и лишние очки подписывать нечем.
      final length = price.form.length < price.formRoundNumbers.length
          ? price.form.length
          : price.formRoundNumbers.length;
      for (var index = 0; index < length; index++) {
        final number = price.formRoundNumbers[index];
        form.add(
          CalendarRound(
            number: number,
            opponents: opponentsIn(byNumber[number]),
            points: price.form[index],
          ),
        );
      }
    }

    // Ближайшие — строго ПОСЛЕ открытого тура: соперника открытого тура
    // человек уже видит на карточке места, под фамилией, и повторять его
    // первой строкой «Ближайших матчей» значило бы занять место ответом на
    // вопрос, который не задавали.
    final fixtures = <CalendarRound>[];
    if (currentRound != null) {
      final upcoming =
          rounds.where((round) => round.round > currentRound).toList()
            ..sort((a, b) => a.round.compareTo(b.round));
      for (final round in upcoming.take(playerCalendarDepth)) {
        fixtures.add(
          CalendarRound(number: round.round, opponents: opponentsIn(round)),
        );
      }
    }

    return PlayerCalendar._(
      // Последние туры формы, от раннего к позднему: спарклайн рядом читается
      // в ту же сторону, и развернуть список здесь значило бы показать одни и
      // те же туры дважды и в разном порядке.
      form: form.length <= playerCalendarDepth
          ? form
          : form.sublist(form.length - playerCalendarDepth),
      fixtures: fixtures,
    );
  }

  /// Календарь, которого нет: ни формы, ни ближайших матчей.
  static const empty = PlayerCalendar._(
    form: <CalendarRound>[],
    fixtures: <CalendarRound>[],
  );

  /// Прошедшие туры формы с очками, от раннего к позднему.
  final List<CalendarRound> form;

  /// Ближайшие туры клуба после открытого.
  final List<CalendarRound> fixtures;
}
