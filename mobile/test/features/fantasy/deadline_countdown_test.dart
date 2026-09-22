import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/time/time_providers.dart';
import 'package:qfl/features/fantasy/widgets/deadline_countdown.dart';
import 'package:qfl/l10n/app_l10n.dart';

/// Обратный отсчёт до дедлайна: переход «тур закрылся» и кто о нём узнаёт.
///
/// Найдено прогоном на эмуляторе (этап 5 недели 10): дедлайн приезжает с
/// сервера уже прошедшим — «потянуть вниз» на туре, который закрылся минуту
/// назад, — и отсчёт сообщал об этом экрану ПРЯМО в фазе построения кадра.
/// Экран в ответ звал `setState`, и кадр падал целиком.
final _deadline = DateTime.utc(2026, 9, 22, 18);

/// Экран, который на закрытие тура отвечает `setState`, — как «Моя команда».
class _Screen extends StatefulWidget {
  const _Screen({required this.deadline});

  final DateTime deadline;

  @override
  State<_Screen> createState() => _ScreenState();
}

class _ScreenState extends State<_Screen> {
  bool _isLocked = false;

  @override
  Widget build(BuildContext context) => Column(
    children: [
      DeadlineCountdown(
        deadline: widget.deadline,
        onExpired: () => setState(() => _isLocked = true),
      ),
      Text(_isLocked ? 'закрыт' : 'открыт'),
    ],
  );
}

Widget _wrap(DateTime deadline, DateTime now) => ProviderScope(
  overrides: [clockProvider.overrideWithValue(() => now)],
  child: MaterialApp(
    theme: AppTheme.dark,
    locale: const Locale('kk'),
    localizationsDelegates: AppL10n.localizationsDelegates,
    supportedLocales: AppL10n.supportedLocales,
    home: Scaffold(body: _Screen(deadline: deadline)),
  ),
);

void main() {
  testWidgets('дедлайн, уехавший в прошлое при обновлении, не роняет кадр', (
    tester,
  ) async {
    // Сервер отдаёт сдвинутый дедлайн (`setup_fantasy_rounds` двигает его за
    // календарём), и на «потянуть вниз» он приезжает уже прошедшим. Сообщить
    // об этом экрану отсчёт обязан — иначе тот останется открытым для правок,
    // которых сервер уже не примет, — но не посреди построения кадра.
    await tester.pumpWidget(
      _wrap(_deadline, _deadline.subtract(const Duration(hours: 2))),
    );
    await tester.pumpAndSettle();
    expect(find.text('открыт'), findsOneWidget);

    await tester.pumpWidget(
      _wrap(
        _deadline.subtract(const Duration(minutes: 5)),
        _deadline.add(const Duration(minutes: 5)),
      ),
    );
    await tester.pumpAndSettle();

    expect(tester.takeException(), isNull);
    expect(find.text('закрыт'), findsOneWidget);
    expect(find.text('Тур жабылды'), findsOneWidget);
  });
}
