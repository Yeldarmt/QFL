import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/club_logo.dart';
import 'package:qfl/core/widgets/club_monogram.dart';

/// Оборачивает логотип в тему и область провайдеров с заданным рубильником.
///
/// Рубильник переопределяется значением, а не ответом `/config/`: проверяется
/// поведение виджета при выключенном показе логотипов, а не загрузка конфига —
/// у той свой тест.
Widget wrap({required bool logosEnabled, required Widget child}) =>
    ProviderScope(
      overrides: [clubLogosEnabledProvider.overrideWithValue(logosEnabled)],
      child: MaterialApp(
        theme: AppTheme.dark,
        home: Scaffold(body: Center(child: child)),
      ),
    );

void main() {
  group('ClubLogo', () {
    // Рубильник `club_logos_enabled` (§5.2) — договорённость с КФФ, а не
    // косметика: выключить показ логотипов надо будет без релиза приложения.
    // До недели 7 его действие не проверял ни один тест — ни для экранов,
    // которые уже шли через `ClubLogo`, ни для трёх экранов недели 3, которые
    // обходили его голой монограммой. Пробел найден pro-review этапа 1.
    testWidgets('при выключенном рубильнике показывает монограмму',
        (tester) async {
      await tester.pumpWidget(
        wrap(
          logosEnabled: false,
          child: const ClubLogo(
            name: 'Қайрат',
            logoUrl: 'https://example.test/kairat.png',
          ),
        ),
      );

      expect(find.byType(ClubMonogram), findsOneWidget);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('при включённом рубильнике грузит картинку по ссылке',
        (tester) async {
      await tester.pumpWidget(
        wrap(
          logosEnabled: true,
          child: const ClubLogo(
            name: 'Қайрат',
            logoUrl: 'https://example.test/kairat.png',
          ),
        ),
      );

      expect(find.byType(Image), findsOneWidget);
    });

    // Плейсхолдер на время СКАЧИВАНИЯ (`loadingBuilder`) виджет-тестом не
    // проверяется: тестовая среда Flutter подменяет HTTP-клиент и отдаёт
    // картинку немедленно, то есть состояние загрузки в ней не наступает.
    // Проверяется живьём — `checks/stage-1-devtools-verify.md`.
    testWidgets('пока картинка разбирается, на месте логотипа монограмма',
        (tester) async {
      // Второе состояние, и оно от загрузки отличается: байты уже пришли,
      // `loadingBuilder` больше не зовут, а первого кадра ещё нет —
      // декодирование асинхронно. Без `frameBuilder` `Image` в этом
      // промежутке не рисует ничего, и в расписании стенда демо №1 у половины
      // клубов стояла дырка вместо логотипа (этап 7 недели 9).
      await tester.pumpWidget(
        wrap(
          logosEnabled: true,
          child: const ClubLogo(
            name: 'Қайрат',
            logoUrl: 'https://example.test/kairat.png',
          ),
        ),
      );

      expect(find.byType(ClubMonogram), findsOneWidget);
    });

    testWidgets('пустая ссылка — монограмма даже при включённом рубильнике',
        (tester) async {
      // Источник не дал логотипа: штатный случай, а не аварийный (§11).
      await tester.pumpWidget(
        wrap(
          logosEnabled: true,
          child: const ClubLogo(name: 'Қайрат', logoUrl: ''),
        ),
      );

      expect(find.byType(ClubMonogram), findsOneWidget);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('монограмма получает фирменный цвет и сторону логотипа',
        (tester) async {
      // Размер и цвет обязаны доезжать до подмены: иначе выключенный рубильник
      // менял бы не только картинку, но и вёрстку строки.
      await tester.pumpWidget(
        wrap(
          logosEnabled: false,
          child: const ClubLogo(
            name: 'Қайрат',
            logoUrl: 'https://example.test/kairat.png',
            colorHex: '#123456',
            size: 24,
          ),
        ),
      );

      final monogram = tester.widget<ClubMonogram>(find.byType(ClubMonogram));
      expect(monogram.colorHex, '#123456');
      expect(monogram.size, 24);
    });
  });
}
