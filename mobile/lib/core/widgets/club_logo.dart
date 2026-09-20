import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:qfl/core/config/config_provider.dart';
import 'package:qfl/core/widgets/club_monogram.dart';
import 'package:qfl/core/widgets/image_placeholder.dart';

/// Логотип клуба, а при его отсутствии — монограмма.
///
/// Три причины показать монограмму, и все три штатные, а не аварийные (§11):
/// показ логотипов выключен рубильником `club_logos_enabled` (§5.2), источник
/// не дал ссылку, картинка не загрузилась. Последнее — обычное дело в офлайне:
/// логотип живёт по внешней ссылке и в кеш ответов не попадает, поэтому в
/// авиарежиме клуб выглядит монограммой, а не битой картинкой.
///
/// Файлов логотипов в репозитории нет и не будет (§11) — сюда они попадают
/// только ссылкой с бэкенда.
///
/// В ядре, а не в справочнике клубов: клуб показывают семь экранов из разных
/// фич, и виджет, спрятанный в одной из них, соседи обходили монограммой —
/// то есть теряли и логотип, и рубильник §5.2 разом.
class ClubLogo extends ConsumerWidget {
  /// Создаёт логотип клуба.
  const ClubLogo({
    required this.name,
    required this.logoUrl,
    this.colorHex,
    this.size = 40,
    this.isRasterized = false,
    super.key,
  });

  /// Название клуба — из него берётся буква монограммы.
  final String name;

  /// Ссылка на логотип; пустая означает «источник ничего не дал».
  final String logoUrl;

  /// Фирменный цвет клуба для монограммы.
  final String? colorHex;

  /// Сторона квадрата.
  final double size;

  /// Логотип попадёт в снимок (`RepaintBoundary.toImage`), а не только
  /// на экран.
  ///
  /// Меняет способ отрисовки на web, и это не оптимизация: HTML-элемент
  /// (`WebHtmlElementStrategy.prefer` ниже) — это платформенный слой, а
  /// `PlatformViewLayer.supportsRasterization()` возвращает `false`
  /// (`rendering/layer.dart:1018`), то есть в растр он не входит. На картинке
  /// шеринга осталась бы пустая клетка — и не только вместо логотипа, но и
  /// вместо монограммы: виджет не отказывает, значит `errorBuilder` не
  /// срабатывает. Байтовый путь на web упирается в CORS хоста логотипов, и там
  /// клуб честно становится монограммой — тем же путём, что в офлайне.
  ///
  /// На iOS и Android разницы нет вовсе: параметр web-only.
  final bool isRasterized;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final monogram = ClubMonogram(name: name, colorHex: colorHex, size: size);
    if (logoUrl.isEmpty || !ref.watch(clubLogosEnabledProvider)) {
      return monogram;
    }

    return ExcludeSemantics(
      child: Image.network(
        logoUrl,
        width: size,
        height: size,
        fit: BoxFit.contain,
        // На web картинка рисуется HTML-элементом, а не байтами через XHR
        // (кроме снимка — см. [isRasterized]).
        // Иначе CanvasKit шлёт preflight-запрос, а хост логотипов отвечает на
        // `OPTIONS` кодом 403 (сам `GET` при этом отдаёт корректный
        // `Access-Control-Allow-Origin`): браузер блокировал загрузку и сыпал
        // в консоль по две CORS-ошибки на клуб — 32 штуки на одном списке.
        // На iOS и Android параметр не действует, CORS там нет вовсе.
        webHtmlElementStrategy: isRasterized
            ? WebHtmlElementStrategy.never
            : WebHtmlElementStrategy.prefer,
        // Пока картинка идёт по сети, на её месте стоит монограмма, а не
        // пустота: иначе шапка клуба и строки таблицы дёргались бы при
        // каждой загрузке.
        loadingBuilder: (context, child, progress) =>
            progress == null ? child : monogram,
        // И пока она разбирается — тоже монограмма: это отдельное состояние,
        // которого `loadingBuilder` уже не касается (почему — в хелпере).
        frameBuilder: placeholderUntilFirstFrame(monogram),
        errorBuilder: (context, error, stackTrace) => monogram,
      ),
    );
  }
}
