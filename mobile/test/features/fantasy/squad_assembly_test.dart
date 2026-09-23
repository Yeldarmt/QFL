import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/money/money.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/club_kit.dart';
import 'package:qfl/core/widgets/player_avatar.dart';
import 'package:qfl/features/fantasy/data/price_catalog.dart';
import 'package:qfl/features/fantasy/data/squad_assembly.dart';
import 'package:qfl/features/fantasy/widgets/assembly_field.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Бюджет серии — сто, как в `season_2026`.
const _budget = Money.fromTenths(1000);

/// Строка прайс-листа: игрок [id] амплуа [position] из клуба [club] за [price].
PlayerPrice _price(
  int id, {
  required PositionEnum position,
  int club = 1,
  String price = '5.0',
}) => PlayerPrice(
  id: id,
  player: PlayerShort(
    id: id,
    name: 'Игрок Номер$id',
    firstName: 'Игрок',
    lastName: 'Номер$id',
    position: position,
    photoUrlAvatar: '',
  ),
  club: TeamShort(
    id: club,
    name: 'Клуб $club',
    nameRu: 'Клуб $club',
    logoUrl: '',
    kitPrimaryColor: '#5A6068',
    kitSecondaryColor: '#FFFFFF',
    kitImageUrl: '',
  ),
  price: price,
  position: position,
  // Поля витрины выбора (этап 5 недели 8) здесь пусты намеренно:
  // этот набор проверяет не их.
  seasonStats: null,
  points: null,
  form: const [],
  formRoundNumbers: const [],
  formAverage: null,
  ownership: null,
  availability: null,
);

/// Пятнадцать по составу §4.1 (2-5-5-3), каждый из своего клуба.
List<PlayerPrice> _fifteen({String price = '5.0'}) => [
  for (var index = 0; index < 2; index++)
    _price(index + 1, position: PositionEnum.gk, club: index + 1, price: price),
  for (var index = 0; index < 5; index++)
    _price(
      index + 3,
      position: PositionEnum.def,
      club: index + 3,
      price: price,
    ),
  for (var index = 0; index < 5; index++)
    _price(
      index + 8,
      position: PositionEnum.mid,
      club: index + 8,
      price: price,
    ),
  for (var index = 0; index < 3; index++)
    _price(
      index + 13,
      position: PositionEnum.fwd,
      club: index + 13,
      price: price,
    ),
];

SquadAssembly _assemble(List<PlayerPrice> picks) {
  var assembly = const SquadAssembly.empty();
  for (final pick in picks) {
    assembly = assembly.add(pick, budget: _budget);
  }
  return assembly;
}

void main() {
  group('сбор состава', () {
    test('места линии кончаются по составу §4.1, а не по бюджету', () {
      // Критерий приёмки: шестнадцатый игрок недоступен на клиенте, а не
      // отклоняется запросом. Мест ровно столько, сколько их в составе.
      final assembly = _assemble([
        for (var id = 1; id <= 3; id++)
          _price(id, position: PositionEnum.gk, club: id),
      ]);

      expect(assembly.filled, 2, reason: 'третий вратарь не помещается');
      expect(assembly.quotaLeftOf(PositionEnum.gk), 0);
      expect(
        assembly.refuse(
          _price(9, position: PositionEnum.gk, club: 9),
          budget: _budget,
        ),
        PickRefusal.positionFull,
      );
    });

    test('дважды одного игрока не берут', () {
      final goalkeeper = _price(1, position: PositionEnum.gk);
      final assembly = _assemble([goalkeeper]);

      expect(
        assembly.refuse(goalkeeper, budget: _budget),
        PickRefusal.alreadyPicked,
      );
    });

    test('четвёртый игрок клуба отклоняется до сохранения', () {
      final assembly = _assemble([
        for (var id = 1; id <= 3; id++)
          _price(id, position: PositionEnum.def, club: 7),
      ]);

      expect(
        assembly.refuse(
          _price(4, position: PositionEnum.def, club: 7),
          budget: _budget,
        ),
        PickRefusal.clubLimit,
      );
      // Тот же игрок из другого клуба берётся: отказ был про клуб, а не про
      // линию — в ней ещё два места.
      expect(
        assembly.refuse(
          _price(4, position: PositionEnum.def, club: 8),
          budget: _budget,
        ),
        isNull,
      );
    });

    test('на кого не хватает денег, того не берут', () {
      final assembly = _assemble(_fifteen(price: '6.0').take(14).toList());

      expect(assembly.spent, const Money.fromTenths(840));
      expect(assembly.remaining(_budget), const Money.fromTenths(160));
      expect(
        assembly.refuse(
          _price(15, position: PositionEnum.fwd, club: 15, price: '16.1'),
          budget: _budget,
        ),
        PickRefusal.budget,
      );
      // Ровно на остаток — законно: собрать состав в сто из ста разрешено.
      expect(
        assembly.refuse(
          _price(15, position: PositionEnum.fwd, club: 15, price: '16.0'),
          budget: _budget,
        ),
        isNull,
      );
    });

    test('бюджет неизвестен — по деньгам не отказываем', () {
      // Серия ещё не загружена: запретить покупку, не зная бюджета, значило бы
      // соврать в дорогую сторону. Отказ придёт от сервера, если он нужен.
      final assembly = _assemble(_fifteen().take(14).toList());

      expect(
        assembly.refuse(
          _price(99, position: PositionEnum.fwd, club: 99, price: '99.0'),
          budget: null,
        ),
        isNull,
      );
    });

    test('пятнадцать расставляются схемой 1-4-4-2, дорогие — в старт', () {
      // Цена в фэнтези — оценка игрока: человек ждёт увидеть в старте тех, на
      // кого потратился. Расстановка не окончательна, перестановки на месте.
      final picks = [
        for (final pick in _fifteen())
          if (pick.position == PositionEnum.def && pick.player.id == 7)
            _price(7, position: PositionEnum.def, club: 7, price: '4.0')
          else
            pick,
      ];
      final rows = _assemble(picks).arrange();

      expect(rows.length, 15);
      final starters = rows.where((row) => row.isStarter).toList();
      expect(starters.length, 11);
      expect(
        starters.where((row) => row.player.position == PositionEnum.gk).length,
        1,
      );
      expect(
        starters.where((row) => row.player.position == PositionEnum.def).length,
        4,
      );
      expect(
        starters.where((row) => row.player.position == PositionEnum.fwd).length,
        2,
      );
      // Подешевевший защитник ушёл на скамейку, а не остался в старте.
      expect(starters.map((row) => row.player.id), isNot(contains(7)));

      final bench = rows.where((row) => !row.isStarter).toList();
      expect(bench.map((row) => row.benchOrder), [1, 2, 3, 4]);
      // Вратарь — последний в очереди автозамен: он выйдет только вместо
      // вратаря, и первым местом занимал бы очередь у тех, кто выйдет вместо
      // любого.
      expect(bench.last.player.position, PositionEnum.gk);
      // Повязок у собранного состава нет: капитана выбирает человек.
      expect(rows.every((row) => !row.isCaptain), isTrue);
    });

    test('убранный игрок освобождает место и деньги', () {
      final assembly = _assemble(_fifteen()).remove(1);

      expect(assembly.filled, 14);
      expect(assembly.isFull, isFalse);
      expect(assembly.quotaLeftOf(PositionEnum.gk), 1);
      expect(assembly.spent, const Money.fromTenths(700));
    });

    testWidgets('на месте линии стоит форма клуба, а не фото игрока', (
      tester,
    ) async {
      // Экран сбора рисует те же `SquadSlot`, что поле «Моей команды» и холст
      // шеринга, и с неделей 10 показывает форму клуба вместо фотографии.
      // Решение принято явно (финальные проверки недели 10): человек переходит
      // со сбора на поле одним сохранением, и две разные карточки в одном
      // сценарии объяснить было бы нечем. Выбирают игрока не здесь, а в шите
      // выбора — там фотография осталась.
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            playerPhotosEnabledProvider.overrideWithValue(true),
            clubKitImagesEnabledProvider.overrideWithValue(true),
          ],
          child: MaterialApp(
            theme: AppTheme.dark,
            locale: const Locale('kk'),
            localizationsDelegates: AppL10n.localizationsDelegates,
            supportedLocales: AppL10n.supportedLocales,
            home: Scaffold(
              body: AssemblyField(
                assembly: _assemble([_price(1, position: PositionEnum.gk)]),
                onSlot: (_, _) {},
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      expect(find.byType(ClubKit), findsWidgets);
      expect(find.byType(PlayerAvatar), findsNothing);
    });
  });
}
