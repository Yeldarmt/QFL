# QFL-W7 · Этап 8 «Шеринг состава и результата тура картинкой» — pro-review

База сравнения: `git diff 4310a68 -- mobile` + untracked (`core/share/`, `features/share/`,
`features/fantasy/widgets/points_line.dart`, `test/features/share/`, `test/support/fake_share.dart`).
Только mobile — backend и landing не тронуты.

Проверено: полное чтение всех изменённых/новых файлов (не только хунков); прослежен путь
рендера картинки (`OverlayEntry` → `RepaintBoundary.toImage`) и его взаимодействие с
существующим `ClubLogo` (`core/widgets/club_logo.dart`) — с погружением в исходники Flutter SDK
(`_network_image_web.dart`, `_web_image_web.dart`, `rendering/layer.dart`) для конкретной находки
ниже; сверка API `share_plus` 13.3.0 (`ShareParams.fileNameOverrides`, `XFile.fromData`) с реально
запиненной версией в `.pub-cache` (не с произвольной); дедуп-сверка новых символов со списком
из этапов 1–7 (Device/Push/ClubSheet и т.д.) — пересечений не найдено; живой прогон
`flutter analyze` (0 issues) и `flutter test` (все прогнанные наборы — 138/138, без падений);
проверка ARB на всех трёх языках (kk/ru/en синхронны, старые ключи `leagueCopyInvite`/
`leagueInviteCopied`/`_copyInvite` нигде не остались — dead-code checker подтвердит отдельно).

## Итог по severity
- 🔴 critical: 0
- 🟠 major: 1
- 🟡 minor: 2
- ⚪ nit: 1

## Находки

- 🟠 major — `mobile/lib/core/share/card_renderer.dart:102-107` + `mobile/lib/core/widgets/club_logo.dart:50-61` — на Flutter Web логотипы клубов не попадут в картинку, даже когда рубильник включён и сеть логотип отдала.
  Проблема: `ClubLogo` на web рендерит `Image.network(..., webHtmlElementStrategy: WebHtmlElementStrategy.prefer)` — это осознанный выбор прошлого этапа (комментарий в файле объясняет CORS-preflight 403 от хоста логотипов). На web `prefer` грузит картинку через `<img>`-элемент как `PlatformViewLayer` (`_web_image_web.dart: ImgElementPlatformView` → `HtmlElementView`), а `PlatformViewLayer.supportsRasterization()` во Flutter SDK явно возвращает `false` (`rendering/layer.dart:1017-1019`) — платформенные view не попадают в растр `toImage()`/`toImageSync()`, framework прямо документирует это как «image which is incomplete». `CardRenderer.render()` строит картинку именно через `RepaintBoundary.toImage()` (строка 85) — то есть на web клетка логотипа в PNG останется пустой (не логотип и не монограмма — просто дыра), при этом на самом экране (не в захвате) логотип виден нормально, и `errorBuilder`/офлайн-путь тут не сработает, потому что ошибки нет вообще.
  Усугубляет то же самое: `_precache` в `card_renderer.dart:106` вызывает `precacheImage(NetworkImage(url), context, onError: (_, _) {})` — голым `NetworkImage` без `webHtmlElementStrategy: prefer`, то есть на web он идёт путём decode-через-XHR (`_fetchImageBytes`), который, по собственному комментарию `club_logo.dart:57-59`, у этого хоста логотипов падает на CORS preflight (403). Ошибка гасится `onError`, и предзагрузка на web фактически не ждёт ничего полезного — оба механизма (precache и сам захват) для логотипов на web не работают, каждый по своей причине.
  На iOS/Android бага нет: `webHtmlElementStrategy` — web-only параметр, там `Image.network` красится обычным Skia-слоем, который `toImage()` захватывает штатно.
  Фикс: не полагаться на `RepaintBoundary.toImage()` для сбора cross-origin картинок на web через html-стратегию. Практичный вариант — специальный путь для карточки на web: либо всегда рисовать монограмму на web (не пытаться грузить `Image.network` внутри `SquadShareCard`/`_Slot` под `kIsWeb`, раз захватить её всё равно нельзя), либо доставать логотип байтами через свой (CORS-открытый) бэкенд-прокси именно для карточки. Если решение — «на web логотипов на картинке нет» и это осознанно принимается, стоит явно зафиксировать это как известное ограничение и добавить тест/девтулз-проверку на этот сценарий, а не оставлять тихую дыру.

- 🟡 minor — `mobile/lib/features/share/round_share_button.dart:21-56` и `mobile/lib/features/share/squad_share_button.dart:28-78` — почти идентичный каркас (`_isSharing`, `IconButton` с тем же тултипом/иконкой, `try/finally` с `setState` и снек по неудаче) продублирован в двух `ConsumerStatefulWidget`. Отличается только сборка карточки/аргументов. Стоит вынести общий `ShareIconButton` (тултип + `Future<bool> Function()` действие + снек-текст неудачи), чтобы третья кнопка шеринга (мини-лига получила отдельный `_ShareInviteButton` с тем же паттерном без `_isSharing`) не плодила четвёртую копию.

- 🟡 minor — `mobile/lib/features/fantasy/widgets/round_summary.dart:99-108` (`_multiplierOf`) и `mobile/lib/features/share/widgets/round_share_card.dart:107-113` (`_captainOf`) — оба линейно ищут в `breakdown.lines` строку с `isCaptain`, чтобы достать капитана/множитель; логика одна и та же, продублированная в двух файлах ради разных полей одного объекта. `RoundBreakdown` — чистая структура данных (не экранный виджет), поэтому вынос геттера `PlayerBreakdown? get captainLine` прямо в `round_breakdown.dart` не противоречит решению 2 kickoff («композиция своя, экраны не переиспользуем») — оно про виджеты, а не про данные.

- ⚪ nit — `mobile/lib/l10n/arb/app_ru.arb` (аналогично kk/en), ключ `@shareAction` — описание утверждает, что подсказка используется «на экранах состава, очков и в строке мини-лиги», но кнопка приглашения в `league_card.dart:152-166` (`_ShareInviteButton`) использует отдельный ключ `leagueShareInvite`, а не `shareAction`. Описание вводит переводчика в заблуждение по фактическому месту использования строки. Фикс: поправить `@shareAction.description`, убрав упоминание мини-лиги.

## Что проверено
Полный диф этапа (`core/share/*`, `features/share/*`, вынос `PointsLine` из `round_summary.dart`,
правка `league_card.dart` — буфер → системный лист, `fantasy_screen.dart`/`points_screen.dart` —
условия показа кнопки, ARB kk/ru/en, `pubspec.yaml`/`pubspec.lock`, `app_harness.dart`
(`overrides`), оба тестовых файла `test/features/share/*` и правка `leagues_test.dart`) прочитан
целиком. `share_plus` 13.3.0 сверен с реально установленным пакетом в `.pub-cache`
(`ShareParams.fileNameOverrides`, `XFile.fromData` — совпадает с кодом `share_channel.dart`).
`flutter analyze` — 0 issues; `flutter test test/features/share test/features/leagues
test/features/fantasy` — 138 passed. Найденная web-специфичная дыра с логотипами доказана
трассировкой исходников Flutter SDK (`_network_image_web.dart`, `_web_image_web.dart`,
`rendering/layer.dart`), а не предположением. Дедуп с публичными именами этапов 1–7
(Device*/Push*/ClubSheet/NoticeCard и т.п.) и с `core/widgets/`, `features/fantasy/widgets/` —
пересечений не найдено; новые файлы `core/share/`/`features/share/` не дублируют ничего
существующего один в один. Devtools-verify и dead-code — отдельными шагами пайплайна, здесь не
подменялись.

## Вердикт
**Approve with comments** — блокирующих для мержа нет на реальных таргетах (iOS/Android), но
web-находка (major) стоит явно решить или сознательно принять как ограничение web-сборки, прежде
чем полагаться на неё в devtools-verify или демо.
