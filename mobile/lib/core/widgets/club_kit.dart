import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/widgets/image_placeholder.dart';

/// Форма клуба картинкой, а при её отсутствии — заливка цветом формы.
///
/// Третий знак клуба рядом с `ClubLogo` и `PlayerAvatar`, и живёт он здесь по
/// той же причине: рубильник §5.2 у каждого свой, и все три обязаны быть
/// видны в одном месте — иначе следующий экран, показавший форму, обойдёт
/// `club_kit_images_enabled` стороной.
///
/// Причины показать заливку вместо картинки штатные, а не аварийные (§11):
/// показ форм выключен рубильником, у клуба нет рендера (новый клуб,
/// неразложенный стенд), картинка не загрузилась. Заливка при этом не
/// «запасной путь», а основа карточки: цвета формы бэкенд обещает непустыми
/// всегда, картинку — нет (этап 2 недели 10).
///
/// Фон под картинкой НЕ красится цветом формы намеренно: рендер футболки сам
/// нарисован в клубных цветах, и жёлтая футболка «Кайрата» на жёлтой заливке
/// перестала бы читаться вовсе. Поэтому с картинкой фон остаётся цветом
/// карточки, а цвет формы держит полоса с фамилией под ней — клуб виден в
/// обоих случаях, но не сам на себе.
class ClubKit extends ConsumerWidget {
  /// Создаёт форму клуба.
  const ClubKit({
    required this.imageUrl,
    required this.color,
    required this.height,
    this.isRasterized = false,
    super.key,
  });

  /// Ссылка на рендер формы; пустая означает «у клуба его нет».
  final String imageUrl;

  /// Цвет формы — им заливается место картинки, когда её не показать.
  final Color color;

  /// Высота места под форму.
  ///
  /// Ширину виджет занимает всю доступную: карточка места узкая, и футболка
  /// вписывается в неё по высоте (`BoxFit.contain`).
  final double height;

  /// Картинка попадёт в снимок для шеринга, а не только на экран.
  ///
  /// Тот же переключатель, что у `PlayerAvatar.isRasterized`, и по той же
  /// причине: на web картинка рисуется HTML-элементом, а платформенный слой в
  /// `RepaintBoundary.toImage` не входит — на холсте осталась бы пустая
  /// клетка вместо футболки.
  final bool isRasterized;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final fill = SizedBox(width: double.infinity, height: height);
    if (imageUrl.isEmpty || !ref.watch(clubKitImagesEnabledProvider)) {
      return ColoredBox(color: color, child: fill);
    }

    return ExcludeSemantics(
      child: SizedBox(
        width: double.infinity,
        height: height,
        child: Image.network(
          imageUrl,
          headers: AppConfig.clientHeaders,
          height: height,
          // `contain`, а не `cover`: рендер формы выше карточки по пропорциям
          // (665×800), и `cover` срезал бы футболке рукава и подол — то есть
          // ровно то, чем различаются формы близких по цвету клубов.
          fit: BoxFit.contain,
          // На web — тем же путём, что логотип и фото: хост медиа отвечает на
          // `OPTIONS` кодом 403, и CanvasKit упирался бы в preflight.
          // Исключение — снимок для шеринга (см. [isRasterized]).
          webHtmlElementStrategy: isRasterized
              ? WebHtmlElementStrategy.never
              : WebHtmlElementStrategy.prefer,
          // Пока картинка идёт по сети и пока разбирается — заливка цветом
          // формы: иначе поле дёргалось бы на каждой загрузке пятнадцати
          // футболок сразу (почему два состояния, а не одно, — в хелпере).
          loadingBuilder: (context, child, progress) =>
              progress == null ? child : ColoredBox(color: color, child: fill),
          frameBuilder: placeholderUntilFirstFrame(
            ColoredBox(color: color, child: fill),
          ),
          errorBuilder: (context, error, stackTrace) =>
              ColoredBox(color: color, child: fill),
        ),
      ),
    );
  }
}
