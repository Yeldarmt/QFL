import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/app_config.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/theme/app_spacing.dart';
import 'package:qfl/core/widgets/image_placeholder.dart';

/// Фото игрока, а при его отсутствии — силуэт.
///
/// Три причины показать силуэт, и все три штатные, а не аварийные (§11): показ
/// фото выключен рубильником `player_photos_enabled`, источник не дал ссылку,
/// картинка не загрузилась. Второе — обычное дело и на живых данных: фото есть
/// у 470 из 502 вышедших на поле, остальные 32 игрока силуэтом и выглядят
/// (замер этапа 1). Третье сегодня — вообще правило, а не исключение: хост
/// фотографий отвечает 403 и идентификатору нашего приложения, и до
/// разблокировки силуэт стоит на месте каждого игрока.
///
/// Силуэт рисуется иконкой, а не картинкой из ассетов: фотографий в
/// репозитории нет и не будет (§11), а собственный ассет ради серого человечка
/// оплачивался бы весом сборки — её базлайн неделя как раз меряет.
///
/// Круг, в отличие от квадратного логотипа клуба (`ClubLogo`): в строке списка
/// оба знака стоят на одном и том же месте, и на одинаковой форме лицо
/// читалось бы вторым логотипом.
class PlayerAvatar extends ConsumerWidget {
  /// Создаёт фото игрока.
  const PlayerAvatar({
    required this.photoUrl,
    this.size = AppSizes.playerAvatarRow,
    this.isRasterized = false,
    super.key,
  });

  /// Ссылка на фото; пустая означает «источник ничего не дал».
  ///
  /// Вариант выбирает вызывающий: в строке списка это `photo_url_avatar`, в
  /// шапке карточки — `photo_url_large`. Достроить один из другого нельзя,
  /// у части файлов хеш в имени (решение 2 kickoff этапа 2).
  final String photoUrl;

  /// Сторона круга.
  final double size;

  /// Фото попадёт в снимок (`RepaintBoundary.toImage`), а не только на экран.
  ///
  /// Тот же переключатель, что у `ClubLogo.isRasterized`, и по той же причине:
  /// HTML-элемент на web — платформенный слой, в растр он не входит, и на
  /// карточке шеринга вместо лица осталась бы пустая клетка. Байтовый путь
  /// упирается в CORS хоста фотографий, и там игрок честно становится
  /// силуэтом — тем же путём, что в офлайне.
  ///
  /// На iOS и Android параметр не действует: он web-only.
  final bool isRasterized;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final silhouette = _Silhouette(size: size);
    if (photoUrl.isEmpty || !ref.watch(playerPhotosEnabledProvider)) {
      return silhouette;
    }

    return ExcludeSemantics(
      child: ClipOval(
        child: Image.network(
          photoUrl,
          headers: AppConfig.clientHeaders,
          width: size,
          height: size,
          // `cover`, а не `contain`: портрет выше круга по пропорциям, и
          // `contain` вписывал бы его целиком, оставляя поля по бокам вместо
          // кадра по лицу.
          fit: BoxFit.cover,
          // На web картинка рисуется HTML-элементом, а не байтами через XHR —
          // по той же причине, что логотип клуба: фотографии лежат на том же
          // хосте, а он отвечает на `OPTIONS` кодом 403, и CanvasKit упирался
          // бы в preflight. Исключение — снимок для шеринга
          // (см. [isRasterized]).
          webHtmlElementStrategy: isRasterized
              ? WebHtmlElementStrategy.never
              : WebHtmlElementStrategy.prefer,
          // Пока картинка идёт по сети, на её месте стоит силуэт, а не пустота:
          // иначе список состава дёргался бы на каждой загрузке.
          loadingBuilder: (context, child, progress) =>
              progress == null ? child : silhouette,
          // И пока она разбирается — тоже силуэт: это отдельное состояние,
          // которого `loadingBuilder` уже не касается (почему — в хелпере).
          frameBuilder: placeholderUntilFirstFrame(silhouette),
          errorBuilder: (context, error, stackTrace) => silhouette,
        ),
      ),
    );
  }
}

/// Плейсхолдер фото: силуэт человека на цвете темы.
class _Silhouette extends StatelessWidget {
  const _Silhouette({required this.size});

  /// Сторона круга.
  final double size;


  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    // Силуэт заменяет фото, а не подписывает игрока: имя стоит рядом, и
    // скринридер иначе читал бы значок отдельным словом.
    return ExcludeSemantics(
      child: Container(
        width: size,
        height: size,
        alignment: Alignment.center,
        decoration: BoxDecoration(
          color: theme.colorScheme.surfaceContainerHighest,
          shape: BoxShape.circle,
        ),
        child: Icon(
          Icons.person,
          // Знак масштабируется вместе с кругом: силуэт стоит и в строке
          // списка, и в шапке карточки игрока.
          size: size * 0.6,
          color: theme.colorScheme.onSurfaceVariant,
        ),
      ),
    );
  }
}
