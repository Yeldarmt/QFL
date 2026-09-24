import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';

/// Разбор пар тура в соперников (критерии приёмки этапа 3 недели 10).
///
/// Отдельно от карточки: пары приходят идентификаторами, названия лежат в
/// справочнике, и ошибка здесь подписала бы игрока чужим соперником молча —
/// кадром экрана такое не ловится, на карточке видна одна строка из трёх букв.
Team _club(int id, String name) => Team(
  id: id,
  name: name,
  nameRu: name,
  city: '',
  logoUrl: '',
  kitPrimaryColor: '#000000',
  kitSecondaryColor: '#FFFFFF',
  kitImageUrl: '',
  stadium: null,
);

void main() {
  final kairat = _club(1, 'Қайрат');
  final astana = _club(2, 'Астана');
  final ordabasy = _club(3, 'Ордабасы');

  test('сторону поля определяет пара, а не строка состава', () {
    final round = RoundOpponents.of(
      fixtures: const [
        RoundFixture(
          id: 1,
          home: 2,
          away: 1,
          homeDifficulty: null,
          awayDifficulty: null,
        ),
      ],
      clubs: [kairat, astana],
    );

    expect(round.of(1).single.club.id, astana.id);
    expect(round.of(1).single.isAway, isTrue);
    expect(round.of(2).single.club.id, kairat.id);
    expect(round.of(2).single.isAway, isFalse);
  });

  test('сдвоенный тур отдаёт обоих соперников', () {
    // Сдвоенный тур выражен самим списком пар (контракт этапа 1): клуб
    // законно встречается в нём дважды, и второй матч терять нельзя.
    final round = RoundOpponents.of(
      fixtures: const [
        RoundFixture(
          id: 1,
          home: 2,
          away: 1,
          homeDifficulty: null,
          awayDifficulty: null,
        ),
        RoundFixture(
          id: 2,
          home: 1,
          away: 3,
          homeDifficulty: null,
          awayDifficulty: null,
        ),
      ],
      clubs: [kairat, astana, ordabasy],
    );

    expect(round.of(1).map((it) => (it.club.id, it.isAway)), [
      (2, true),
      (3, false),
    ]);
  });

  test('сложность достаётся стороне клуба, а не его сопернику', () {
    // Самая дорогая ошибка этого этапа и самая тихая: перепутанные стороны
    // показали бы лидеру лёгкий матч там, где он тяжёлый, — и человек выбрал
    // бы состав по перевёрнутой подсказке, ничего не заметив.
    final round = RoundOpponents.of(
      fixtures: const [
        RoundFixture(
          id: 1,
          home: 2,
          away: 1,
          homeDifficulty: 2,
          awayDifficulty: 5,
        ),
      ],
      clubs: [kairat, astana],
    );

    expect(round.of(1).single.difficulty, 5, reason: 'гостям тяжело');
    expect(round.of(2).single.difficulty, 2, reason: 'хозяевам легко');
  });

  test('сложности нет — соперник остаётся соперником', () {
    // Таблицы сезона ещё нет: бэкенд отдаёт `null`, и уровень не выдумывается.
    final round = RoundOpponents.of(
      fixtures: const [
        RoundFixture(
          id: 1,
          home: 2,
          away: 1,
          homeDifficulty: null,
          awayDifficulty: null,
        ),
      ],
      clubs: [kairat, astana],
    );

    expect(round.of(1).single.difficulty, isNull);
  });

  test('клуб, которого нет в справочнике, соперником не становится', () {
    // Справочник у нового пользователя доезжает не мгновенно, и подписать
    // соперника в этот момент нечем: пустая скобка читалась бы как потеря
    // данных, а не как «ещё грузится».
    final round = RoundOpponents.of(
      fixtures: const [
        RoundFixture(
          id: 1,
          home: 2,
          away: 1,
          homeDifficulty: null,
          awayDifficulty: null,
        ),
      ],
      clubs: [kairat],
    );

    expect(round.of(1), isEmpty);
    expect(round.of(2).single.club.id, kairat.id);
  });

  test('у клуба без матча и у игрока без клуба соперников нет', () {
    final round = RoundOpponents.of(
      fixtures: const [
        RoundFixture(
          id: 1,
          home: 2,
          away: 1,
          homeDifficulty: null,
          awayDifficulty: null,
        ),
      ],
      clubs: [kairat, astana],
    );

    expect(round.of(3), isEmpty, reason: 'клуб в туре не играет');
    expect(round.of(null), isEmpty, reason: 'справочник оставил без клуба');
    expect(RoundOpponents.empty.of(1), isEmpty, reason: 'тур неизвестен');
  });
}
