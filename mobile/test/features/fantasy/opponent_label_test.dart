import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/api/export.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/features/fantasy/data/round_opponents.dart';
import 'package:qfl/features/fantasy/fixture_difficulty_providers.dart';
import 'package:qfl/features/fantasy/widgets/opponent_label.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Подпись соперника со сложностью (критерии приёмки этапа 4 недели 11).
///
/// Проверяется то, чего не видно на прогоне: что число и цвет пришли из
/// справочника, а не из кода, что уровень произносится словом, и что без
/// настроенной шкалы соперник остаётся подписанным как прежде.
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

const _scale = {
  5: FixtureDifficultyLevel(
    level: 5,
    name: 'Өте қиын',
    nameKk: 'Өте қиын',
    nameRu: 'Очень тяжёлый',
    color: '#80072D',
  ),
  1: FixtureDifficultyLevel(
    level: 1,
    name: 'Өте жеңіл',
    nameKk: 'Өте жеңіл',
    nameRu: 'Очень лёгкий',
    color: '#69DB7C',
  ),
};

Widget _wrap(
  Opponent opponent, {
  Map<int, FixtureDifficultyLevel> scale = _scale,
}) => ProviderScope(
  overrides: [fixtureDifficultyProvider.overrideWithValue(scale)],
  child: MaterialApp(
    theme: AppTheme.dark,
    locale: const Locale('kk'),
    localizationsDelegates: AppL10n.localizationsDelegates,
    supportedLocales: AppL10n.supportedLocales,
    home: Scaffold(
      body: Center(child: OpponentLabel(opponent: opponent)),
    ),
  ),
);

Color _badgeColor(WidgetTester tester) {
  final box = tester.widget<Container>(
    find.descendant(
      of: find.byType(OpponentLabel),
      matching: find.byType(Container),
    ),
  );
  return (box.decoration! as BoxDecoration).color!;
}

void main() {
  testWidgets('плашка показывает число уровня и его цвет', (tester) async {
    await tester.pumpWidget(
      _wrap(const Opponent(club: _astana, isAway: true, difficulty: 5)),
    );

    expect(find.text('5'), findsOneWidget);
    expect(_badgeColor(tester), const Color(0xFF80072D));
  });

  testWidgets('цвет и число берутся из справочника, а не из номера уровня', (
    tester,
  ) async {
    // Тот же соперник с другим уровнем — другой цвет: администратор двигает
    // пороги, и плашка обязана следовать за справочником, а не за кодом.
    await tester.pumpWidget(
      _wrap(const Opponent(club: _astana, isAway: false, difficulty: 1)),
    );

    expect(find.text('1'), findsOneWidget);
    expect(_badgeColor(tester), const Color(0xFF69DB7C));
  });

  testWidgets('уровень произносится словом, а не цветом', (tester) async {
    // §8: цвет скринридер не читает, а дальтонику он не говорит ничего.
    final handle = tester.ensureSemantics();
    await tester.pumpWidget(
      _wrap(const Opponent(club: _astana, isAway: true, difficulty: 5)),
    );

    expect(
      find.bySemanticsLabel('Қарсылас қиындығы: Өте қиын'),
      findsOneWidget,
    );
    expect(
      find.bySemanticsLabel('Астана командасымен қонақта'),
      findsOneWidget,
      reason: 'подпись клуба вслух не потерялась',
    );
    handle.dispose();
  });

  testWidgets('шкалы нет — соперник подписан как прежде, без плашки', (
    tester,
  ) async {
    // Конфиг не доехал или администратор шкалу не завёл: соперник законно
    // показывается без цвета, а не пропадает вместе с ней.
    await tester.pumpWidget(
      _wrap(
        const Opponent(club: _astana, isAway: true, difficulty: 5),
        scale: const {},
      ),
    );

    expect(find.text('АСТ (Қ)'), findsOneWidget);
    expect(find.text('5'), findsNothing);
  });

  testWidgets('сложности у пары нет — плашки тоже нет', (tester) async {
    // Таблицы сезона ещё нет: бэкенд отдаёт `null`, и выдуманного уровня на
    // экране не появляется.
    await tester.pumpWidget(
      _wrap(const Opponent(club: _astana, isAway: false)),
    );

    expect(find.text('АСТ (Ү)'), findsOneWidget);
    expect(find.byType(Container), findsNothing);
  });

  testWidgets('цвет из справочника не разобрался — плашка остаётся с числом', (
    tester,
  ) async {
    // Строка цвета приходит извне, и её формату доверять нельзя: число важнее
    // цвета, поэтому пропадает именно цвет.
    await tester.pumpWidget(
      _wrap(
        const Opponent(club: _astana, isAway: true, difficulty: 5),
        scale: const {
          5: FixtureDifficultyLevel(
            level: 5,
            name: 'Өте қиын',
            nameKk: 'Өте қиын',
            nameRu: 'Очень тяжёлый',
            color: 'бордовый',
          ),
        },
      ),
    );

    expect(find.text('5'), findsOneWidget);
  });
}
