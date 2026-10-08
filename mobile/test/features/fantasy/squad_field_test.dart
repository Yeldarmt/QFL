import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/armband.dart';
import 'package:qfl/core/widgets/club_kit.dart';
import 'package:qfl/core/widgets/position_label.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/data/squad_layout.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_providers.dart';
import 'package:qfl/features/fantasy/squad_view_providers.dart';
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
  kitImageUrl: 'https://example.test/kit-kairat.png',
);

/// Соперник из справочника: название на карточку берётся оттуда, а тур отдаёт
/// только пары идентификаторов (контракт этапа 1 недели 10).
const _astana = Team(
  id: 2,
  name: 'Астана',
  nameRu: 'Астана',
  city: 'Астана',
  logoUrl: '',
  kitPrimaryColor: '#0EA5E9',
  kitSecondaryColor: '#FFFFFF',
  kitImageUrl: '',
  stadium: null,
  shortName: 'АСТ',
);

/// Клуб без короткого имени: `short_name` не заполняет ни провайдер, ни
/// seed-команда, и на стенде он пуст у всех шестнадцати.
const _ordabasy = Team(
  id: 3,
  name: 'Ордабасы',
  nameRu: 'Ордабасы',
  city: 'Шымкент',
  logoUrl: '',
  kitPrimaryColor: '#16A34A',
  kitSecondaryColor: '#FFFFFF',
  kitImageUrl: '',
  stadium: null,
);

/// Тур, где «Кайрат» играет [isAway] у [rival].
///
/// [difficulty] — сложность матча для «Кайрата»; `null` — таблицы сезона нет и
/// плашки не будет (по умолчанию: сложность проверяется своими тестами).
RoundOpponents _round(
  Team rival, {
  bool isAway = true,
  Team? second,
  int? difficulty,
}) => RoundOpponents.of(
  fixtures: [
    if (isAway)
      RoundFixture(
        id: 1,
        home: rival.id,
        away: _kairat.id,
        homeDifficulty: null,
        awayDifficulty: difficulty,
      )
    else
      RoundFixture(
        id: 1,
        home: _kairat.id,
        away: rival.id,
        homeDifficulty: difficulty,
        awayDifficulty: null,
      ),
    if (second != null)
      RoundFixture(
        id: 2,
        home: _kairat.id,
        away: second.id,
        homeDifficulty: difficulty,
        awayDifficulty: null,
      ),
  ],
  clubs: [rival, ?second],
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

/// Шкала сложности, как её отдаёт `/config/`; по умолчанию не настроена.
const _scale = {
  5: FixtureDifficultyLevel(
    level: 5,
    name: 'Өте қиын',
    nameKk: 'Өте қиын',
    nameRu: 'Очень тяжёлый',
    color: '#80072D',
  ),
};

Widget _wrap(
  Widget field, {
  bool kitsEnabled = true,
  Map<int, FixtureDifficultyLevel> scale = const {},
}) => ProviderScope(
  overrides: [
    playerPhotosEnabledProvider.overrideWithValue(true),
    clubKitImagesEnabledProvider.overrideWithValue(kitsEnabled),
    fixtureDifficultyProvider.overrideWithValue(scale),
  ],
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

/// Холст выше телефонного: пятнадцать строк списка в 800 точек не встают, а
/// `ListView` монтирует только видимые — половина состава не попала бы в
/// дерево вовсе. Ширина остаётся телефонной: на ней строка и тесна.
Future<void> _tall(WidgetTester tester) async {
  tester.view
    ..physicalSize = const Size(360, 2400)
    ..devicePixelRatio = 1;
  addTearDown(tester.view.reset);
}

void main() {
  _heightsGroup();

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

  testWidgets('линия из пяти защитников с соперниками — одна строка на 360', (
    tester,
  ) async {
    // Критерий приёмки этапа и самое узкое место недели: в карточку 96 точек
    // добавились картинка формы и вторая строка текста, а пятеро защитников —
    // предел линии. `Wrap` переносит лишнего молча, без исключения, поэтому
    // проверяется верх карточек, а не `takeException`.
    await _phone(tester);
    final wide = Squad(
      rows: [
        _row(1, PositionEnum.gk, starter: true),
        for (var id = 2; id <= 6; id++)
          _row(id, PositionEnum.def, starter: true),
        for (var id = 7; id <= 10; id++)
          _row(id, PositionEnum.mid, starter: true),
        _row(11, PositionEnum.fwd, starter: true),
        for (var bench = 0; bench < 4; bench++)
          _row(
            12 + bench,
            PositionEnum.mid,
            starter: false,
            benchOrder: bench + 1,
          ),
      ],
      isInherited: false,
    );

    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(wide),
          isLocked: false,
          // Клуб без короткого имени: подпись длиннее трёх букв — тот случай,
          // в котором строка соперника и стала бы шире карточки.
          opponents: _round(_ordabasy),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(topsOf(tester, [2, 3, 4, 5, 6]).toSet(), hasLength(1));
    expect(find.text('Ордабасы (Қ)'), findsNWidgets(15));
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

  testWidgets('повязка стоит В углу плитки с формой, а не строкой под ней', (
    tester,
  ) async {
    // Требование с приёмки этапа 3 недели 10, как в FPL (`17.14.40.jpg`).
    // Не только вид: строка бейджей под отделкой занимала около 48 точек, из-за
    // которых с холста шеринга ушёл соперник, — и вернулся он ровно с её
    // уходом.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    final armband = find.descendant(
      of: find.ancestor(
        of: find.text('Нөмір11'),
        matching: find.byType(SquadSlot),
      ),
      matching: find.byType(Armband),
    );
    expect(armband, findsOneWidget);

    // Повязка лежит НАД картинкой формы, а не под фамилией: у общего предка
    // это `Stack`, и внутри него стоит `ClubKit`.
    final stack = find
        .ancestor(of: armband, matching: find.byType(Stack))
        .first;
    expect(
      find.descendant(of: stack, matching: find.byType(ClubKit)),
      findsOneWidget,
    );
    // Обводка — чтобы жёлтая повязка не пропала на жёлтой форме «Кайрата»:
    // цвет повязки и есть фирменный цвет приложения.
    expect(tester.widget<Armband>(armband).onKit, isTrue);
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

  testWidgets('форма клуба приезжает картинкой, а не только цветом', (
    tester,
  ) async {
    // Главное этого этапа: на месте фото теперь футболка (решение 1 kickoff).
    // Цвет формы при этом с карточки не ушёл — на нём стоит фамилия.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    final kits = tester.widgetList<ClubKit>(find.byType(ClubKit));
    expect(kits, hasLength(15), reason: 'по форме на каждого из пятнадцати');
    expect(
      kits.every(
        (kit) => kit.imageUrl == 'https://example.test/kit-kairat.png',
      ),
      isTrue,
    );
  });

  testWidgets('выключенный рубильник оставляет заливку цветом формы', (
    tester,
  ) async {
    // Рубильник §5.2: на рендерах видны спонсоры, включая букмекера, и гасить
    // их может понадобиться без релиза. Карточка при этом не пустеет —
    // заливка цветом формы не запасной путь, а её основа (этап 2).
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(layout: SquadLayout.of(_squad()), isLocked: false),
        kitsEnabled: false,
      ),
    );
    await tester.pumpAndSettle();

    expect(find.byType(Image), findsNothing);
    expect(find.byType(ClubKit), findsNWidgets(15));
    expect(find.text('Нөмір1'), findsOneWidget);
  });

  testWidgets('вратарь выходит в той же форме, что и полевые', (tester) async {
    // Решение 2 разбивки недели: вратарской формы у нас нет ни одной, и
    // заводить её неделя не стала. Линия ворот отличается от прочих местом на
    // поле, а не цветом, — в отличие от FPL, и это принято явно.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    ClubKit kitOf(int id) => tester.widget<ClubKit>(
      find.descendant(
        of: find.ancestor(
          of: find.text('Нөмір$id'),
          matching: find.byType(SquadSlot),
        ),
        matching: find.byType(ClubKit),
      ),
    );

    expect(kitOf(1).imageUrl, kitOf(2).imageUrl);
  });

  testWidgets('соперник и сторона поля стоят под фамилией', (tester) async {
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          opponents: _round(_astana),
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Коротким именем клуба: карточка шириной 96 точек, и название целиком
    // ужалось бы многоточием.
    expect(find.text('АСТ (Қ)'), findsNWidgets(15));
  });

  testWidgets('плашка сложности встаёт в карточку, не разрывая линию', (
    tester,
  ) async {
    // Самое узкое место шкалы: плашка добавилась к подписи на карточке в 96
    // точек, и линия из пяти защитников — предел. `Wrap` переносит лишнее
    // молча, поэтому проверяется верх карточек, а не `takeException`.
    await _phone(tester);
    final wide = Squad(
      rows: [
        _row(1, PositionEnum.gk, starter: true),
        for (var id = 2; id <= 6; id++)
          _row(id, PositionEnum.def, starter: true),
        for (var id = 7; id <= 10; id++)
          _row(id, PositionEnum.mid, starter: true),
        _row(11, PositionEnum.fwd, starter: true),
        for (var id = 12; id <= 15; id++)
          _row(id, PositionEnum.mid, starter: false, benchOrder: id - 11),
      ],
      isInherited: false,
    );

    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(wide),
          isLocked: false,
          // Клуб без короткого имени: подпись длиннее трёх букв — вместе с
          // плашкой это самая широкая строка соперника, какая бывает.
          opponents: _round(_ordabasy, difficulty: 5),
        ),
        scale: _scale,
      ),
    );
    await tester.pumpAndSettle();

    expect(topsOf(tester, [2, 3, 4, 5, 6]).toSet(), hasLength(1));
    expect(find.text('5'), findsNWidgets(15));
  });

  testWidgets('дома и в гостях различаются знаком, а не порядком слов', (
    tester,
  ) async {
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          opponents: _round(_astana, isAway: false),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('АСТ (Ү)'), findsNWidgets(15));
  });

  testWidgets('клуб без короткого имени подписывается названием целиком', (
    tester,
  ) async {
    // `short_name` на стенде пуст у всех шестнадцати клубов: его не пишет ни
    // провайдер, ни seed-команда (решение 3 kickoff). Выдумывать код из
    // названия нельзя — «Жетісу» и «Жеңіс» дали бы один и тот же.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          opponents: _round(_ordabasy),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Ордабасы (Қ)'), findsNWidgets(15));
  });

  testWidgets('без матча в туре строки соперника нет вовсе', (tester) async {
    // Не пустая скобка и не прочерк: у клуба может не быть матча в туре, и
    // «(Қ)» без названия читалось бы как потерянные данные.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    expect(find.textContaining('('), findsNothing);
  });

  testWidgets('сдвоенный тур показывает обоих соперников', (tester) async {
    // Сдвоенный тур выражен самим списком пар (контракт этапа 1), и показать
    // один матч из двух значило бы соврать о туре.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          opponents: _round(_astana, second: _ordabasy),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('АСТ (Қ)'), findsNWidgets(15));
    expect(find.text('Ордабасы (Ү)'), findsNWidgets(15));
  });

  testWidgets('соперник звучит скринридеру словами, а не буквой в скобке', (
    tester,
  ) async {
    // «(Қ)» вслух не говорит ничего, а сокращение клуба читается по буквам:
    // карточка обязана произносить и то и другое словами — и одним узлом
    // вместе с фамилией, амплуа и повязкой.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          opponents: _round(_astana),
        ),
      ),
    );
    await tester.pumpAndSettle();

    final captain = tester.getSemantics(
      find.ancestor(
        of: find.text('Нөмір11'),
        matching: find.byType(SquadSlot),
      ),
    );

    expect(captain.label, contains('Нөмір11'));
    expect(captain.label, contains('Астана командасымен қонақта'));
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

  testWidgets(
    'список показывает тех же пятнадцать, сгруппированных по линиям',
    (
      tester,
    ) async {
      // Критерий приёмки этапа: список — представление того же состава, а не
      // второй экран. Проверяется, что в нём ровно те же пятнадцать и что линии
      // подписаны: на газоне их читает расположение, в списке читать нечем.
      await _tall(tester);
      await tester.pumpWidget(
        _wrap(
          SquadField(
            layout: SquadLayout.of(_squad()),
            isLocked: false,
            mode: SquadViewMode.list,
            opponents: _round(_astana),
          ),
        ),
      );
      await tester.pumpAndSettle();

      for (var id = 1; id <= 15; id++) {
        expect(find.text('Нөмір$id'), findsOneWidget);
      }
      // Газона в списке нет вовсе: карточки места — это другое представление.
      expect(find.byType(SquadSlot), findsNothing);
      // Свой клуб строка не называет — его несёт форма слева, как на карточке
      // поля: два названия клубов подряд читались перечислением, и кто из них
      // чей, говорила только буква в скобке (найдено прогоном на эмуляторе).
      expect(find.text('Қайрат'), findsNothing);
      expect(find.text('Қақпашы'), findsOneWidget);
      expect(find.text('Шабуылшы'), findsOneWidget);
    },
  );

  testWidgets('строка списка читается скринридером одним узлом', (
    tester,
  ) async {
    // Тот же набор фактов, что у карточки на поле, и одним касанием: фамилия,
    // амплуа, повязка и соперник. Соперник при этом звучит названием клуба, а
    // не буквой в скобке, — как на карточке.
    await _tall(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          mode: SquadViewMode.list,
          opponents: _round(_astana),
        ),
      ),
    );
    await tester.pumpAndSettle();

    final captain = tester.getSemantics(
      find.ancestor(of: find.text('Нөмір11'), matching: find.byType(ListTile)),
    );

    expect(captain.label, contains('Нөмір11'));
    expect(captain.label, contains('Шабуылшы'));
    expect(captain.label, contains('Капитан'));
    expect(captain.label, contains('Астана'));
  });

  testWidgets('в списке сдвоенного тура видны оба соперника', (tester) async {
    // На карточке в 96 точек второй соперник переносится под первого, и на
    // холсте шеринга строка тогда убирается вовсе (этап 4). В строке списка
    // места хватает обоим — показывать один матч из двух не приходится.
    await _tall(tester);
    await tester.pumpWidget(
      _wrap(
        SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          mode: SquadViewMode.list,
          opponents: _round(_astana, second: _ordabasy),
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('АСТ (Қ)'), findsNWidgets(15));
    expect(find.text('Ордабасы (Ү)'), findsNWidgets(15));
  });

  testWidgets('подписи амплуа стоят у занятых мест скамейки, у пустых — нет', (
    tester,
  ) async {
    // Критерий приёмки этапа. Скамейка добирается пустыми местами до четырёх,
    // и подпись над таким местом обещала бы амплуа, которого состав не давал.
    await _phone(tester);
    final half = Squad(
      rows: [
        _row(1, PositionEnum.gk, starter: true),
        for (var id = 2; id <= 5; id++)
          _row(id, PositionEnum.def, starter: true),
        for (var id = 6; id <= 9; id++)
          _row(id, PositionEnum.mid, starter: true),
        for (var id = 10; id <= 11; id++)
          _row(id, PositionEnum.fwd, starter: true),
        _row(12, PositionEnum.gk, starter: false, benchOrder: 1),
        _row(13, PositionEnum.def, starter: false, benchOrder: 2),
      ],
      isInherited: false,
    );

    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(half), isLocked: false)),
    );
    await tester.pumpAndSettle();

    expect(find.byType(PositionLabel), findsNWidgets(2));
    expect(find.text('Қақпашы'), findsOneWidget);
    expect(find.text('Қорғаушы'), findsOneWidget);
  });

  testWidgets('подпись места на скамейке не дублирует амплуа карточки', (
    tester,
  ) async {
    // То же исключение, что у подписи линии на экране сбора: амплуа звучит из
    // карточки, и без него скринридер читал бы его дважды на каждое место.
    await _phone(tester);
    await tester.pumpWidget(
      _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
    );
    await tester.pumpAndSettle();

    // Подпись видна глазами — четыре запасных, все полузащитники...
    expect(find.text('Жартылай қорғаушы'), findsNWidgets(4));
    // ...но своего узла у неё нет: амплуа звучит только из карточки, и ровно
    // один раз — вместе с фамилией и очередью замены.
    expect(find.bySemanticsLabel('Жартылай қорғаушы'), findsNothing);
    final bench = tester.getSemantics(
      find.ancestor(of: find.text('Нөмір12'), matching: find.byType(SquadSlot)),
    );
    expect(bench.label, contains('Нөмір12'));
    expect('Жартылай қорғаушы'.allMatches(bench.label), hasLength(1));
  });

  testWidgets('переключение представления не наследует прокрутку поля', (
    tester,
  ) async {
    // Найдено прогоном на эмуляторе: поле и список — один и тот же `ListView`,
    // и без ключа они делят одну позицию прокрутки. Высота содержимого у них
    // разная, поэтому поле, прокрученное к скамейке, открывало список с
    // середины — на обрезанной строке и без заголовка.
    await _phone(tester);
    Widget field(SquadViewMode mode) => _wrap(
      SizedBox(
        height: 400,
        child: SquadField(
          layout: SquadLayout.of(_squad()),
          isLocked: false,
          mode: mode,
        ),
      ),
    );

    await tester.pumpWidget(field(SquadViewMode.pitch));
    await tester.pumpAndSettle();
    await tester.drag(find.byType(SquadField), const Offset(0, -300));
    await tester.pumpAndSettle();

    double offset() =>
        tester.state<ScrollableState>(find.byType(Scrollable)).position.pixels;
    expect(offset(), greaterThan(0));

    await tester.pumpWidget(field(SquadViewMode.list));
    await tester.pumpAndSettle();
    expect(offset(), 0);

    // Своя позиция у каждого, а не сброс обоих: поле помнит, где его оставили.
    await tester.pumpWidget(field(SquadViewMode.pitch));
    await tester.pumpAndSettle();
    expect(offset(), greaterThan(0));
  });

  testWidgets(
    'пустой состав держит верхнее поле сам: переключателя над ним нет',
    (tester) async {
      await _phone(tester);

      // Над собранным составом экран рисует переключатель Поле/Список со
      // своим полем, и список отдаёт ему половину шага. Над пустым
      // переключателя нет (`fantasy_screen.dart` рисует его при
      // `!layout.isEmpty`), и отступ под шапкой обязан остаться полным —
      // иначе плашка закрытого тура встаёт к шапке вплотную.
      EdgeInsets topPadding() {
        final list = tester.widget<ListView>(
          find
              .descendant(
                of: find.byType(SquadField),
                matching: find.byType(ListView),
              )
              .first,
        );
        return list.padding! as EdgeInsets;
      }

      await tester.pumpWidget(
        _wrap(SquadField(layout: SquadLayout.of(null), isLocked: true)),
      );
      await tester.pumpAndSettle();
      expect(topPadding().top, AppSpacing.lg);

      await tester.pumpWidget(
        _wrap(SquadField(layout: SquadLayout.of(_squad()), isLocked: false)),
      );
      await tester.pumpAndSettle();
      expect(topPadding().top, AppSpacing.sm);
    },
  );
}

/// Этап 3a QFL-closed-test: карточки одной высоты, слово не рвётся.
void _heightsGroup() {
  group('высота карточек и подписей (AC-3a.4)', () {
    PlayerShort named(int id, PositionEnum position, String lastName) =>
        PlayerShort(
          id: id,
          name: lastName,
          firstName: '',
          lastName: lastName,
          position: position,
          photoUrlAvatar: '',
        );

    SquadPlayer row(
      PlayerShort player, {
      required bool starter,
      int? benchOrder,
    }) => SquadPlayer(
      player: player,
      club: _kairat,
      isStarter: starter,
      benchOrder: benchOrder,
      isCaptain: false,
      isViceCaptain: false,
    );

    // 412 — ширина, на которой «Қақпашы» встаёт в одну строку, а «Жартылай
    // қорғаушы» — в две: только там равенство подписей что-то доказывает.
    for (final width in [360.0, 412.0]) {
      testWidgets(
        'линия и скамейка на ${width.toInt()}: высоты равны, '
        'слово в одну строку',
        (
          tester,
        ) async {
          tester.view
            ..physicalSize = Size(width, 800)
            ..devicePixelRatio = 1;
          addTearDown(tester.view.reset);
          final squad = Squad(
            rows: [
              row(named(1, PositionEnum.gk, 'Ворота'), starter: true),
              row(named(2, PositionEnum.def, 'Сатанов'), starter: true),
              row(named(3, PositionEnum.def, 'Килама Килама'), starter: true),
              row(named(4, PositionEnum.def, 'Мухаметханов'), starter: true),
              for (var i = 0; i < 4; i++)
                row(
                  named(
                    20 + i,
                    i == 0 ? PositionEnum.mid : PositionEnum.gk,
                    'Запас$i',
                  ),
                  starter: false,
                  benchOrder: i + 1,
                ),
            ],
            isInherited: false,
          );
          await tester.pumpWidget(
            _wrap(SquadField(layout: SquadLayout.of(squad), isLocked: false)),
          );
          await tester.pumpAndSettle();

          double heightOf(String name) => tester
              .getSize(
                find.ancestor(
                  of: find.text(name),
                  matching: find.byType(SquadSlot),
                ),
              )
              .height;

          // Линия: «Килама Килама» в две строки, остальные в одну — а карточки
          // одной высоты.
          expect(heightOf('Сатанов'), heightOf('Килама Килама'));
          expect(heightOf('Мухаметханов'), heightOf('Килама Килама'));
          // Без этого равенство выше ничего не доказывает: двухстрочная фамилия
          // действительно выше однострочной.
          expect(
            tester.getSize(find.text('Килама Килама')).height,
            greaterThan(tester.getSize(find.text('Сатанов')).height * 1.5),
          );
          // «Мухаметханов» не рвётся по буквам: одна строка.
          final mukhametkhanov = tester.getSize(find.text('Мухаметханов'));
          final satanov = tester.getSize(find.text('Сатанов'));
          expect(
            mukhametkhanov.height,
            lessThanOrEqualTo(satanov.height + 0.5),
          );

          // Скамейка: ячейки подписей одной высоты, подписи прижаты к общему
          // низу, карточки начинаются на одной линии.
          final labels = find.byType(PositionLabel);
          final benchLabels = [
            for (var i = 0; i < 4; i++)
              labels.at(labels.evaluate().length - 4 + i),
          ];
          final cells = [
            for (final label in benchLabels)
              find.ancestor(of: label, matching: find.byType(Align)).first,
          ];
          expect({
            for (final cell in cells) tester.getSize(cell).height,
          }, hasLength(1));
          expect(
            {for (final label in benchLabels) tester.getBottomLeft(label).dy},
            hasLength(1),
          );
          if (width == 412) {
            // Без этого равенство ячеек тривиально: подписи и правда разной
            // высоты — одна в строку, другая в две.
            expect(
              {for (final label in benchLabels) tester.getSize(label).height},
              hasLength(2),
            );
          }
          expect(
            {for (var i = 0; i < 4; i++) heightOf('Запас$i')},
            hasLength(1),
          );
          expect(
            {
              for (var i = 0; i < 4; i++)
                tester
                    .getTopLeft(
                      find.ancestor(
                        of: find.text('Запас$i'),
                        matching: find.byType(SquadSlot),
                      ),
                    )
                    .dy,
            },
            hasLength(1),
          );
          expect(tester.takeException(), isNull);
        },
      );
    }

    testWidgets('сбор состава: ряд одной высоты, пустое место тоже', (
      tester,
    ) async {
      await _phone(tester);
      SquadSlot picked(int id, String lastName) => SquadSlot(
        player: row(named(id, PositionEnum.def, lastName), starter: true),
      );
      await tester.pumpWidget(
        _wrap(
          SingleChildScrollView(
            child: PositionRow(
              position: PositionEnum.def,
              slots: [
                picked(2, 'Сатанов'),
                picked(3, 'Килама Килама'),
                picked(4, 'Мухаметханов'),
                picked(5, 'Лотоцкий'),
                const SquadSlot(),
              ],
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();

      final slots = find.byType(SquadSlot);
      double height(int index) => tester.getSize(slots.at(index)).height;
      double top(int index) => tester.getTopLeft(slots.at(index)).dy;
      // На 360 в ряд встают три карточки: первый ряд — с двухстрочной
      // фамилией, второй — игрок и свободное место.
      expect(top(0), top(2));
      expect(top(3), greaterThan(top(0)));
      expect({height(0), height(1), height(2)}, hasLength(1));
      expect(height(3), height(4));
      expect(tester.takeException(), isNull);
    });
  });
}
