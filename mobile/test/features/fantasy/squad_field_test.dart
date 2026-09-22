import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/widgets/squad_field.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Поле состава по раскладке FPL (критерии приёмки этапа 5 недели 9).
///
/// Проверяется то, что нельзя увидеть на прогоне и о чём легко забыть: узкий
/// экран, семантика карточки и происхождение цвета. Как это выглядит — предмет
/// прогона на устройстве, а не теста.
const _kairat = TeamShort(
  id: 1,
  name: 'Қайрат',
  nameRu: 'Кайрат',
  logoUrl: '',
  kitPrimaryColor: '#F5C04E',
  kitSecondaryColor: '#000000',
  kitImageUrl: '',
);

PlayerShort _player(int id, PositionEnum position) => PlayerShort(
  id: id,
  name: 'Ойыншы Нөмір$id',
  firstName: 'Ойыншы',
  lastName: 'Нөмір$id',
  position: position,
  photoUrlAvatar: '',
);

SquadPlayer _row(
  int id,
  PositionEnum position, {
  required bool starter,
  TeamShort? club = _kairat,
  int? benchOrder,
  bool captain = false,
  bool viceCaptain = false,
}) => SquadPlayer(
  player: _player(id, position),
  club: club,
  isStarter: starter,
  benchOrder: benchOrder,
  isCaptain: captain,
  isViceCaptain: viceCaptain,
);

/// Полный состав §4.1: одиннадцать в старте по схеме 1-4-4-2 и четверо на
/// скамейке.
Squad _squad({TeamShort? club = _kairat}) {
  final positions = [
    PositionEnum.gk,
    ...List.filled(4, PositionEnum.def),
    ...List.filled(4, PositionEnum.mid),
    ...List.filled(2, PositionEnum.fwd),
  ];

  return Squad(
    rows: [
      for (final (index, position) in positions.indexed)
        _row(
          index + 1,
          position,
          starter: true,
          club: club,
          captain: index == 10,
          viceCaptain: index == 1,
        ),
      for (var bench = 0; bench < 4; bench++)
        _row(
          12 + bench,
          PositionEnum.mid,
          starter: false,
          club: club,
          benchOrder: bench + 1,
        ),
    ],
    isInherited: false,
  );
}

Widget _wrap(Widget field) => ProviderScope(
  overrides: [playerPhotosEnabledProvider.overrideWithValue(true)],
  child: MaterialApp(
    theme: AppTheme.dark,
    locale: const Locale('kk'),
    localizationsDelegates: AppL10n.localizationsDelegates,
    supportedLocales: AppL10n.supportedLocales,
    home: Scaffold(body: field),
  ),
);

/// Экран телефона, на котором поле теснее всего: пять защитников в ряд.
Future<void> _phone(WidgetTester tester) async {
  tester.view
    ..physicalSize = const Size(360, 800)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}

void main() {
  /// Верх карточек игроков [ids] — по нему видно, лежат ли они в одной строке.
  List<double> topsOf(WidgetTester tester, Iterable<int> ids) => [
    for (final id in ids)
      tester
          .getTopLeft(
            find.ancestor(
              of: find.text('Нөмір$id'),
              matching: find.byType(SquadSlot),
            ),
          )
          .dy,
  ];

  testWidgets('линия защиты остаётся одной строкой на ширине 360', (
    tester,
  ) async {
    // Главный критерий этапа держится на этом: подписи амплуа сняты, потому
    // что «линии читаются расположением». Разорванная на 3+1 линия читается
    // как две разные — и показывает схему, которой команда не играет.
    // Карточка фиксированной ширины 96 давала ровно это (pro-review этапа 5);
    // `takeException` такое не ловит — `Wrap` переносит молча.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    expect(topsOf(tester, [2, 3, 4, 5]).toSet(), hasLength(1));
  });

  testWidgets('скамейка из четверых тоже остаётся одной строкой', (
    tester,
  ) async {
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    expect(topsOf(tester, [12, 13, 14, 15]).toSet(), hasLength(1));
  });

  testWidgets('на ширине 360 поле не переполняется', (tester) async {
    // Критерий приёмки: закрепляется тестом, а не прогоном. Карточка выросла
    // фотографией и полосой отделки, и линия из пяти защитников — первое, что
    // вылезло бы за экран.
    await _phone(tester);

    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.byType(SquadSlot), findsNWidgets(15));
  });

  testWidgets('карточка читается скринридером: фамилия, амплуа, повязка', (
    tester,
  ) async {
    // Подписей амплуа на газоне нет (решение 2 kickoff), и произносит его
    // теперь только карточка. Без этого узла амплуа исчезло бы из интерфейса
    // для скринридера совсем — а не «стало бы менее удобным».
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    final captain = tester.getSemantics(
      find.ancestor(
        of: find.text('Нөмір11'),
        matching: find.byType(SquadSlot),
      ),
    );

    expect(captain.label, contains('Нөмір11'));
    expect(captain.label, contains('Шабуылшы'));
    expect(captain.label, contains('Капитан'));
  });

  testWidgets('очередь замены звучит словом, а не одной цифрой', (
    tester,
  ) async {
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    final first = tester.getSemantics(
      find.ancestor(
        of: find.text('Нөмір12'),
        matching: find.byType(SquadSlot),
      ),
    );

    expect(first.label, contains('Ауыстыру кезегі: 1'));
  });

  testWidgets('карточка залита цветом формы клуба', (tester) async {
    // Цвет приходит строкой контракта и разрешается бэкендом (§4.1, этап 4):
    // клиент его не додумывает, поэтому проверяется именно значение, а не
    // «какой-нибудь цвет».
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    final fills = tester
        .widgetList<Container>(find.byType(Container))
        .where((box) => box.color == const Color(0xFFF5C04E));

    expect(
      fills,
      hasLength(15),
      reason: 'по заливке на каждого игрока состава',
    );
  });

  testWidgets('игрок без клуба остаётся на цвете темы, а не пропадает', (
    tester,
  ) async {
    // Законный случай: клуб серии пуст у игрока, которого справочник оставил
    // без клуба (`PlayerPrice.club` — `null`).
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad(club: null)),
          isLocked: false,
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('Нөмір1'), findsOneWidget);
  });

  testWidgets('подпись линии на экране сбора не дублирует амплуа карточки', (
    tester,
  ) async {
    // `PositionRow` живёт на экране СБОРА состава, и подпись амплуа там нужна
    // глазам. Но карточка теперь произносит амплуа сама — без исключения
    // скринридер читал бы его дважды на каждую линию (pro-review этапа 5).
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        PositionRow(
          position: PositionEnum.def,
          slots: [
            SquadSlot(player: _row(2, PositionEnum.def, starter: true)),
          ],
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Подпись видна глазами...
    expect(find.text('Қорғаушы'), findsOneWidget);
    // ...но своего узла у неё нет: амплуа звучит только из карточки.
    expect(find.bySemanticsLabel('Қорғаушы'), findsNothing);
    expect(find.bySemanticsLabel('Нөмір2, Қорғаушы'), findsOneWidget);
  });

  testWidgets('пустой состав рисуется тем же полем и показывает все места', (
    tester,
  ) async {
    // Пустое поле — первое, что видит новый пользователь: оно показывает, ЧТО
    // предстоит собрать, и потому идёт тем же газоном, а не заглушкой.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(null), isLocked: false)),
    );
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.byType(SquadSlot), findsNWidgets(15));
  });
}
