import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
// `Override` живёт в `misc.dart`: основная библиотека Riverpod 3 его не
// экспортирует, хотя `ProviderScope.overrides` требует именно его.
import 'package:flutter_riverpod/misc.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/api/api_exception.dart';
import 'package:qfl/core/auth/session_providers.dart';
import 'package:qfl/core/auth/token_store.dart';
import 'package:qfl/core/l10n/enum_labels.dart';
import 'package:qfl/core/theme/app_colors.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/team_emblem.dart';
import 'package:qfl/features/fantasy/data/my_team_repository.dart';
import 'package:qfl/features/fantasy/my_team_providers.dart';
import 'package:qfl/features/fantasy/widgets/team_emblem_sheet.dart';
import 'package:qfl/features/fantasy/widgets/team_header.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Эмблема команды пользователя (критерии приёмки этапа 6 недели 9).
///
/// Проверяется то, чего не видно на прогоне: что набор в витрине берётся из
/// перечисления контракта, что запись уходит парой одним запросом и что
/// незнакомый сервер не оставляет на месте эмблемы пустоту.

MyTeam _team({
  EmblemSymbolEnum symbol = EmblemSymbolEnum.shield,
  EmblemColorEnum color = EmblemColorEnum.gold,
}) => MyTeam(
  id: 7,
  name: 'Менің командам',
  series: 1,
  budgetLeft: '12.5',
  chipsUsed: const {},
  round: null,
  squad: null,
  freeTransfers: null,
  transferBaseline: null,
  chip: null,
  emblemSymbol: symbol,
  emblemColor: color,
);

/// Репозиторий, помнящий записанную эмблему.
class _Repository implements MyTeamRepository {
  _Repository({this.failure});

  /// Отказ сервера вместо записи; `null` — запись проходит.
  final ApiException? failure;

  /// Пары, ушедшие на сервер, по порядку.
  final List<(EmblemSymbolEnum, EmblemColorEnum)> written = [];

  MyTeam _team$ = _team();

  /// Имена, ушедшие вместе с эмблемой: без имени сервер отвечает 400.
  final writtenNames = <String>[];

  /// Отказ ПЕРВОГО чтения команды: так состояние провайдера остаётся без
  /// значения — то самое положение, в котором правка эмблемы молча ничего не
  /// делала (pro-review этапа 7).
  ApiException? firstFetchFailure;

  /// Команды в серии нет вовсе: чтение отвечает пустотой, а не отказом.
  bool hasNoTeam = false;

  @override
  Future<MyTeam?> fetchMyTeam() async {
    if (firstFetchFailure case final failure?) {
      firstFetchFailure = null;
      throw failure;
    }
    return hasNoTeam ? null : _team$;
  }

  @override
  Future<MyTeam> setEmblem({
    required String name,
    required EmblemSymbolEnum symbol,
    required EmblemColorEnum color,
  }) async {
    if (failure case final failure?) throw failure;
    written.add((symbol, color));
    writtenNames.add(name);
    return _team$ = _team(symbol: symbol, color: color);
  }

  @override
  Future<MyTeam> createTeam(String name) => throw UnimplementedError();

  @override
  Future<SquadUpdated> setSquad(SquadWrite squad) => throw UnimplementedError();

  @override
  Future<MyTeam> playChip(ChipEnum chip) => throw UnimplementedError();

  @override
  Future<MyTeam> cancelChip() => throw UnimplementedError();
}

Widget _wrap(Widget child, {List<Override> overrides = const []}) =>
    ProviderScope(
      overrides: overrides,
      child: MaterialApp(
        theme: AppTheme.dark,
        locale: const Locale('kk'),
        localizationsDelegates: AppL10n.localizationsDelegates,
        supportedLocales: AppL10n.supportedLocales,
        home: Scaffold(body: child),
      ),
    );

/// Цвет подложки эмблемы.
Color _backgroundOf(WidgetTester tester) {
  final container = tester.widget<Container>(
    find
        .descendant(
          of: find.byType(TeamEmblem),
          matching: find.byType(Container),
        )
        .first,
  );
  return (container.decoration! as BoxDecoration).color!;
}

/// Шапка команды с подменённым репозиторием и вошедшим пользователем.
Future<void> _pumpHeader(WidgetTester tester, _Repository repository) async {
  FlutterSecureStorage.setMockInitialValues({
    'auth.access': 'a1',
    'auth.refresh': 'r1',
  });
  final store = await TokenStore.open();

  await tester.pumpWidget(
    _wrap(
      Consumer(
        builder: (context, ref, _) {
          final team = ref.watch(myTeamProvider).value;
          if (team == null) return const SizedBox.shrink();
          return TeamHeader(
            team: team,
            onDeadlinePassed: () {},
            onEmblem: () => showTeamEmblemSheet(context),
          );
        },
      ),
      overrides: [
        tokenStoreProvider.overrideWithValue(store),
        myTeamRepositoryProvider.overrideWithValue(repository),
      ],
    ),
  );
  await tester.pumpAndSettle();
}

/// Открывает лист выбора эмблемы из шапки.
Future<void> _openSheet(WidgetTester tester) async {
  await tester.tap(find.byTooltip('Эмблеманы өзгерту'));
  await tester.pumpAndSettle();
}

void main() {
  group('TeamEmblem', () {
    testWidgets('рисует символ набора на цвете набора', (tester) async {
      await tester.pumpWidget(
        _wrap(
          const TeamEmblem(
            symbol: EmblemSymbolEnum.leopard,
            color: EmblemColorEnum.teal,
          ),
        ),
      );

      expect(find.byIcon(Icons.pets), findsOneWidget);
      expect(_backgroundOf(tester), AppColors.emblemTeal);
    });

    testWidgets('незнакомый набор не оставляет пустого места', (tester) async {
      // Сервер вправе добавить символ до того, как приложение обновится:
      // генератор сводит такое значение к `$unknown`, и эмблема обязана
      // остаться знаком, а не дырой в шапке.
      await tester.pumpWidget(
        _wrap(
          const TeamEmblem(
            symbol: EmblemSymbolEnum.$unknown,
            color: EmblemColorEnum.$unknown,
          ),
        ),
      );

      expect(find.byIcon(Icons.shield), findsOneWidget);
      expect(_backgroundOf(tester), AppColors.emblemSteel);
    });

    testWidgets('знак контрастен и на светлом слоте, и на тёмном', (
      tester,
    ) async {
      // Цвет знака считается от заливки, а не берётся из темы: белый символ
      // на золоте пропал бы, чёрный на стали — тоже.
      await tester.pumpWidget(
        _wrap(
          const TeamEmblem(
            symbol: EmblemSymbolEnum.star,
            color: EmblemColorEnum.gold,
          ),
        ),
      );
      expect(tester.widget<Icon>(find.byIcon(Icons.star)).color, Colors.black);

      await tester.pumpWidget(
        _wrap(
          const TeamEmblem(
            symbol: EmblemSymbolEnum.star,
            color: EmblemColorEnum.steel,
          ),
        ),
      );
      expect(tester.widget<Icon>(find.byIcon(Icons.star)).color, Colors.white);
    });
  });

  group('выбор эмблемы', () {
    testWidgets('шапка показывает эмблему команды и открывает выбор', (
      tester,
    ) async {
      await _pumpHeader(tester, _Repository());

      expect(find.byType(TeamEmblem), findsOneWidget);
      // Скринридеру эмблема говорит не «щит на золотом», а что случится по
      // нажатию: символ и цвет человек увидит в самом листе.
      expect(
        find.bySemanticsLabel('Эмблеманы өзгерту'),
        findsOneWidget,
        reason: 'сама эмблема молчит, говорит область нажатия',
      );
    });

    testWidgets('витрина показывает весь набор контракта', (tester) async {
      await _pumpHeader(tester, _Repository());
      await _openSheet(tester);

      final l10n = AppL10n.of(tester.element(find.byType(Wrap).first));
      for (final symbol in EmblemSymbolEnum.$valuesDefined) {
        expect(
          find.bySemanticsLabel(symbol.label(l10n)),
          findsOneWidget,
          reason: 'символа ${symbol.json} нет в витрине',
        );
      }
      for (final color in EmblemColorEnum.$valuesDefined) {
        expect(
          find.bySemanticsLabel(color.label(l10n)),
          findsOneWidget,
          reason: 'цвета ${color.json} нет в витрине',
        );
      }
    });

    testWidgets('выбранная пара уходит одним запросом и видна в шапке', (
      tester,
    ) async {
      final repository = _Repository();
      await _pumpHeader(tester, repository);
      await _openSheet(tester);

      await tester.tap(find.bySemanticsLabel('Барыс'));
      await tester.pumpAndSettle();
      await tester.tap(find.bySemanticsLabel('Көгілдір'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Сақтау'));
      await tester.pumpAndSettle();

      expect(repository.written, [
        (EmblemSymbolEnum.leopard, EmblemColorEnum.teal),
      ], reason: 'символ и цвет пишутся парой, а не двумя запросами');
      expect(
        repository.writtenNames,
        ['Менің командам'],
        reason:
            'имя уезжает неизменным вместе с эмблемой: без него сервер '
            'отвечает 400 (найдено прогоном на устройстве, этап 7)',
      );
      expect(find.byIcon(Icons.pets), findsOneWidget);
      expect(_backgroundOf(tester), AppColors.emblemTeal);
    });

    testWidgets('пока ничего не выбрано, сохранять нечего', (tester) async {
      final repository = _Repository();
      await _pumpHeader(tester, repository);
      await _openSheet(tester);

      await tester.tap(find.text('Сақтау'));
      await tester.pumpAndSettle();

      expect(repository.written, isEmpty);
      expect(
        find.text('Эмблема сақталды'),
        findsNothing,
        reason: 'кнопка, пишущая ту же эмблему, обещала бы изменение',
      );
    });

    testWidgets('отказ сервера лист не закрывает', (tester) async {
      final repository = _Repository(failure: const ApiUnavailable());
      await _pumpHeader(tester, repository);
      await _openSheet(tester);

      await tester.tap(find.bySemanticsLabel('Барыс'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Сақтау'));
      await tester.pumpAndSettle();

      expect(
        find.text('Сақтау'),
        findsOneWidget,
        reason: 'причина отказа относится к тому, на что человек смотрит',
      );
      expect(find.byIcon(Icons.pets), findsWidgets);
    });
  });

  group('правка эмблемы без прочитанной команды', () {
    // Состояние без значения — не выдумка: обновление «Моей команды» могло
    // осесть отказом, пока лист выбора открыт. Молчаливый выход в этом месте
    // лист принимает за успех и показывает «эмблема сохранена», не сохранив
    // ничего (pro-review этапа 7).
    test('команда перечитывается, и эмблема всё равно уходит', () async {
      final repository = _Repository()
        ..firstFetchFailure = const ApiUnavailable();
      final container = await _container(repository);
      addTearDown(container.dispose);

      // Первое чтение отказало — значения в состоянии нет.
      await container
          .read(myTeamProvider.future)
          .catchError((Object _) => null);
      expect(container.read(myTeamProvider).value, isNull);

      await container
          .read(myTeamProvider.notifier)
          .setEmblem(EmblemSymbolEnum.leopard, EmblemColorEnum.teal);

      expect(repository.written, [
        (EmblemSymbolEnum.leopard, EmblemColorEnum.teal),
      ]);
      expect(repository.writtenNames, ['Менің командам']);
    });

    test('команды нет вовсе — отказ, а не тихий успех', () async {
      final repository = _Repository()..hasNoTeam = true;
      final container = await _container(repository);
      addTearDown(container.dispose);
      await container.read(myTeamProvider.future);

      await expectLater(
        container
            .read(myTeamProvider.notifier)
            .setEmblem(EmblemSymbolEnum.leopard, EmblemColorEnum.teal),
        throwsA(isA<ApiNotFound>()),
      );
      expect(
        repository.written,
        isEmpty,
        reason: 'писать эмблему некому: команды в серии нет',
      );
    });
  });
}

/// Контейнер с вошедшим пользователем и подменённым репозиторием.
Future<ProviderContainer> _container(_Repository repository) async {
  FlutterSecureStorage.setMockInitialValues({
    'auth.access': 'a1',
    'auth.refresh': 'r1',
  });
  final store = await TokenStore.open();

  return ProviderContainer(
    overrides: [
      tokenStoreProvider.overrideWithValue(store),
      myTeamRepositoryProvider.overrideWithValue(repository),
    ],
  );
}
