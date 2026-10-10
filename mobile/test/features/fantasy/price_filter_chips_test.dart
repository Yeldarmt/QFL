import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/features/fantasy/widgets/price_filter_chips.dart';
import 'package:qfl/l10n/app_l10n.dart';

import '../../support/fixtures.dart' as fixtures;

/// Выбор клуба и порядка в фильтрах (AC-6b.2): нижний лист со списком вместо
/// выпадающего меню, которое на 360×640 и крупном шрифте обрезало хвост.
final List<Team> _clubs = [
  for (var i = 1; i <= 16; i++) Team.fromJson(fixtures.team(i, 'Клуб $i')),
  Team.fromJson(fixtures.team(17, 'Улытау')),
];

Widget _wrap(Widget child) => ProviderScope(
  child: MaterialApp(
    theme: AppTheme.dark,
    locale: const Locale('ru'),
    localizationsDelegates: AppL10n.localizationsDelegates,
    supportedLocales: AppL10n.supportedLocales,
    // Самый крупный кегль: на нём лист показывает меньше всего пунктов.
    builder: (context, app) => MediaQuery(
      data: MediaQuery.of(
        context,
      ).copyWith(textScaler: const TextScaler.linear(2)),
      child: app!,
    ),
    home: Scaffold(body: child),
  ),
);

void main() {
  Future<void> smallPhone(WidgetTester tester) async {
    tester.view.physicalSize = const Size(360, 640);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
  }

  testWidgets('последний клуб докручивается и выбирается', (tester) async {
    await smallPhone(tester);
    int? chosen = -1;
    await tester.pumpWidget(
      _wrap(
        ClubFilterChip(
          clubs: _clubs,
          selected: null,
          onChanged: (id) => chosen = id,
        ),
      ),
    );

    await tester.tap(find.byType(FilterChip));
    await tester.pumpAndSettle();
    expect(find.byType(MenuAnchor), findsNothing);

    await tester.scrollUntilVisible(
      find.text('Улытау'),
      200,
      scrollable: find.descendant(
        of: find.byType(BottomSheet),
        matching: find.byType(Scrollable),
      ),
    );
    await tester.tap(find.text('Улытау'));
    await tester.pumpAndSettle();

    expect(chosen, 17);
    expect(find.byType(BottomSheet), findsNothing);
  });

  testWidgets('«все клубы» возвращает null, закрытие листа — ничего', (
    tester,
  ) async {
    await smallPhone(tester);
    final calls = <int?>[];
    await tester.pumpWidget(
      _wrap(
        ClubFilterChip(clubs: _clubs, selected: 3, onChanged: calls.add),
      ),
    );

    await tester.tap(find.byType(FilterChip));
    await tester.pumpAndSettle();
    tester.state<NavigatorState>(find.byType(Navigator)).pop();
    await tester.pumpAndSettle();
    expect(calls, isEmpty);

    await tester.tap(find.byType(FilterChip));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Все клубы'));
    await tester.pumpAndSettle();
    expect(calls, [null]);
  });

  testWidgets('9-й порядок сортировки докручивается и выбирается', (
    tester,
  ) async {
    await smallPhone(tester);
    Sort? chosen;
    await tester.pumpWidget(
      _wrap(
        SortFilterChip(sort: Sort.minusPrice, onChanged: (s) => chosen = s),
      ),
    );

    await tester.tap(find.byType(FilterChip));
    await tester.pumpAndSettle();
    expect(find.byType(MenuAnchor), findsNothing);

    await tester.scrollUntilVisible(
      find.text('По фамилии'),
      200,
      scrollable: find.descendant(
        of: find.byType(BottomSheet),
        matching: find.byType(Scrollable),
      ),
    );
    await tester.tap(find.text('По фамилии'));
    await tester.pumpAndSettle();

    expect(chosen, Sort.name);
  });

  testWidgets('строка клуба — как в профиле, открывает тот же лист', (
    tester,
  ) async {
    await smallPhone(tester);
    int? chosen = -1;
    await tester.pumpWidget(
      _wrap(
        ClubFilterRow(
          clubs: _clubs,
          selected: 2,
          onChanged: (id) => chosen = id,
        ),
      ),
    );

    // Как `ClubRow` профиля: имя клуба строкой, подпись «Клуб» под ним.
    expect(find.text('Клуб 2'), findsOneWidget);
    expect(find.text('Клуб'), findsOneWidget);
    await tester.tap(find.byType(ListTile));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Все клубы'));
    await tester.pumpAndSettle();

    expect(chosen, isNull);
  });
}
