import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/theme/app_theme.dart';
import 'package:qfl/core/widgets/player_avatar.dart';

/// Оборачивает фото в тему и область провайдеров с заданным рубильником.
///
/// Рубильник переопределяется значением, а не ответом `/config/`: проверяется
/// поведение виджета при выключенном показе фотографий, а не загрузка конфига —
/// у той свой тест.
Widget wrap({required bool photosEnabled, required Widget child}) =>
    ProviderScope(
      overrides: [playerPhotosEnabledProvider.overrideWithValue(photosEnabled)],
      child: MaterialApp(
        theme: AppTheme.dark,
        home: Scaffold(body: Center(child: child)),
      ),
    );

void main() {
  group('PlayerAvatar', () {
    // Рубильник `player_photos_enabled` (§5.2, этап 2) — предмет
    // договорённости с КФФ и открытый правовой вопрос §12, а не косметика:
    // выключить показ портретов надо будет настройкой деплоя, без релиза.
    // Бэкенд при выключенном флаге ссылок не отдаёт, но клиент на это не
    // полагается — иначе показ зависел бы от того, что сервер уже обновлён.
    testWidgets('при выключенном рубильнике показывает силуэт', (tester) async {
      await tester.pumpWidget(
        wrap(
          photosEnabled: false,
          child: const PlayerAvatar(photoUrl: 'https://example.test/10.png'),
        ),
      );

      expect(find.byIcon(Icons.person), findsOneWidget);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('при включённом рубильнике грузит фото по ссылке',
        (tester) async {
      await tester.pumpWidget(
        wrap(
          photosEnabled: true,
          child: const PlayerAvatar(photoUrl: 'https://example.test/10.png'),
        ),
      );

      expect(find.byType(Image), findsOneWidget);
    });

    // Плейсхолдер на время СКАЧИВАНИЯ (`loadingBuilder`) виджет-тестом не
    // проверяется по той же причине, что у логотипа клуба: тестовая среда
    // Flutter подменяет HTTP-клиент и отдаёт картинку немедленно, то есть
    // состояние загрузки в ней не наступает.
    testWidgets('пока фото разбирается, на его месте силуэт', (tester) async {
      // Состояние между «байты пришли» и «первый кадр готов»: `loadingBuilder`
      // его уже не покрывает, и без `frameBuilder` на месте лица была бы
      // дырка. У логотипа клуба это поймано кадром прогона на стенде демо №1
      // (этап 7 недели 9), у фото — та же отрисовка.
      await tester.pumpWidget(
        wrap(
          photosEnabled: true,
          child: const PlayerAvatar(photoUrl: 'https://example.test/10.png'),
        ),
      );

      expect(find.byIcon(Icons.person), findsOneWidget);
    });

    testWidgets('пустая ссылка — силуэт даже при включённом рубильнике',
        (tester) async {
      // Источник не дал фото: так выглядят 32 игрока из 502 (замер этапа 1) —
      // штатный случай, а не аварийный.
      await tester.pumpWidget(
        wrap(
          photosEnabled: true,
          child: const PlayerAvatar(photoUrl: ''),
        ),
      );

      expect(find.byIcon(Icons.person), findsOneWidget);
      expect(find.byType(Image), findsNothing);
    });

    testWidgets('силуэт занимает ту же сторону, что и фото', (tester) async {
      // Размер обязан доезжать до подмены: иначе выключенный рубильник менял
      // бы не только картинку, но и вёрстку строки.
      await tester.pumpWidget(
        wrap(
          photosEnabled: false,
          child: const PlayerAvatar(photoUrl: '', size: 24),
        ),
      );

      final size = tester.getSize(find.byType(PlayerAvatar));
      expect(size, const Size(24, 24));
    });

    testWidgets('фото не объявляется скринридеру картинкой', (tester) async {
      // Имя игрока стоит в строке рядом, и объявленная картинка добавляла бы к
      // нему «изображение» из ниоткуда — ровно то, от чего `ClubLogo`
      // закрывается тем же `ExcludeSemantics`. Проверяется именно ветка с
      // картинкой: силуэт рисуется иконкой без подписи и своих узлов не даёт.
      final handle = tester.ensureSemantics();
      await tester.pumpWidget(
        wrap(
          photosEnabled: true,
          child: const PlayerAvatar(photoUrl: 'https://example.test/10.png'),
        ),
      );

      // Узел берётся у самой картинки: `ExcludeSemantics` не даёт ей своего,
      // и поиск поднимается к предку, у которого признака картинки нет.
      // Снять обёртку — `Image` заведёт узел с признаком, и проверка упадёт.
      expect(
        tester.getSemantics(find.byType(Image)).flagsCollection.isImage,
        isFalse,
      );
      handle.dispose();
    });
  });
}
