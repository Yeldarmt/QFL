# pro-review — QFL-W6, этап 8 «Диплинк приглашения и возврат стартового экрана»

База сравнения: `git diff 8cc58ce..HEAD` (пусто, новых коммитов нет) + `git diff HEAD` /
`git status --short` — этап целиком в рабочем дереве, не закоммичен.

Контекст: mobile/ (Flutter). Конвенции: `CLAUDE.md` (корень) + `.claude/pipeline.config.md`.

## Проверено дополнительно к чтению кода
- `flutter analyze` — 0 issues (baseline 0, соблюдён).
- `flutter test` — 419 passed, 1 skipped (live) — соответствует STAGES.md («было 403»), падений нет.
- Дедуп со списком ядра, накопленным этапами 1–7 (auth/*, l10n/*, money, navigation, time,
  football/points_format, widgets/*, fantasy/*, leagues/*, profile/*) — совпадений/почти-дублей не
  найдено. `core/deeplinks/deep_link.dart` — новая, не пересекающаяся ни с чем из списка
  функциональность (нормализация входящего URI, а не разбор фэнтези/лиг/очков).
- Радиус изменённых общих файлов: `app_router.dart`, `app_routes.dart`, `app_config.dart` —
  только новые добавления (impacted routes сверены — `leaguesJoin`/`join/:code` нигде за
  пределами `leagues_screen.dart` (уже существующий вызов) и роутера не используются); `redirect`
  на уровне GoRouter — новый, конфликтов с существующими `AccountGuard`/`protected_paths` нет
  (guard живёт на уровне виджета, не на уровне `redirect`).
- Отдельно по заданию: `AppRoutes` не задублирована — `deep_link.dart` только нормализует внешний
  URI в путь, сопоставление с зарегистрированными роутами остаётся за `go_router`; отсутствие
  константы полного пути для `join/:code` обосновано в докстроке `AppRoutes.leaguesJoin` и
  реально оправдано — код никогда не строится изнутри приложения, только приходит снаружи через
  `AppConfig.inviteLinkBase`.

## Находки

🔴 Critical: 0
🟠 Major: 0
🟡 Minor: 2
⚪ Nit: 0

- 🟡 Minor — `mobile/lib/core/config/app_config.dart:30` — докстрока ссылается на несуществующую функцию `parseDeepLink` ("разбор ссылки не изменится: `parseDeepLink` читает путь, а не схему"), а реальная функция называется `deepLinkLocation` (`mobile/lib/core/deeplinks/deep_link.dart:32`, вызывается в `app_router.dart:44`). Единственное место в дифе с этим именем — похоже на неотредактированный после переименования комментарий.
  Фикс: заменить `parseDeepLink` на `deepLinkLocation` в комментарии.

- 🟡 Minor — `mobile/lib/features/leagues/widgets/league_card.dart:125-129` (+ ARB-ключ `leagueShareInvite`) — вторая кнопка в строке приглашения использует иконку `Icons.ios_share_outlined` (стандартная иконка нативного шеринга) и l10n-ключ `leagueShareInvite`/`leagueShareInvite`, но по нажатию только кладёт текст в буфер обмена (`_copyInvite`), системный лист шеринга не открывается — это осознанное и хорошо задокументированное решение kickoff (нет домена/пакета до недели 7), но иконка и имя ключа создают несовпадающее с реальным поведением ожидание («сейчас откроется шаринг»), хотя подпись кнопки (tooltip) во всех трёх ARB корректно говорит «Скопировать/Copy/Көшіру». Расхождение только между иконкой/именем ключа и фактическим действием.
  Фикс: иконка попроще (`Icons.link` / `Icons.content_copy_outlined`) до недели 7, когда появится настоящий шеринг; либо переименовать ключ в `leagueCopyInvite`, оставив `ios_share_outlined` на потом, когда появится System Share Sheet.

## Что дополнительно проверено адверсариально (без находок)
- `deepLinkLocation`: своя схема с host (`qfl://leagues/join/ABC`), пустой authority
  (`qfl:///leagues/join/ABC`), `https` с реальным доменом, хвостовой слэш, query+fragment,
  внутренний путь (без схемы, должен вернуть `null` — иначе цикл редиректов), `qfl://` без пути.
  Всё покрыто `test/core/deeplinks/deep_link_test.dart` и логически корректно (проверено чтением +
  прогоном тестов).
- `initialLocation` через `ref.read(sessionProvider)`: `tokenStoreProvider` подставляется в `main()`
  синхронно ДО `runApp` (await `TokenStore.open()` перед `ProviderScope`), поэтому `ref.read` в
  момент создания роутера не читает временный/неинициализированный дефолт — гонки нет.
  `ref.read` (не `watch`) оправдан комментарием и подтверждён тестом «routerProvider отдаёт один и
  тот же роутер».
  Найден правильно.
- Повторный диплинк на открытое приложение (`onNewIntent` → `pushRouteInformation`) не копит экраны
  — подтверждено тестом и `launchMode="singleTop"` в `AndroidManifest.xml`.
- Гость по ссылке-приглашению: `JoinLeagueScreen` (не изменена в этом этапе, код-параметр заведён
  заранее на этапе 7) оборачивает форму в `AccountGuard`; после входа `push`/pop возвращает на тот
  же путь `/leagues/join/<code>`, форма показывается с уже подставленным кодом — подтверждено
  тестом.
- ARB: `comingSoonTitle`/`comingSoonBody` вычищены из всех трёх локалей (kk/ru/en) синхронно,
  `ComingSoonView` удалён, `StatusView` (использованный внутри него) остался — используется в 12+
  других местах, не осиротел. Новые ключи (`leagueShareInvite`, `leagueInviteMessage`,
  `leagueInviteCopied`) присутствуют и заполнены во всех трёх ARB одинаково по структуре.
- Android/iOS deep-link конфигурация (`intent-filter` без `BROWSABLE`, `CFBundleURLTypes`,
  отсутствие `flutter_deeplinking_enabled`/`FlutterDeepLinkingEnabled`) — соответствует
  задокументированному в README и комментариях поведению Flutter по умолчанию (доставка ссылок
  включена без явного флага); `singleTop` уже стоял до этого этапа.

## Вердикт

**Approve with comments.**

Что сделано хорошо: диплинк на свою схему реализован по всем сценариям из критериев приёмки
(холодный старт, открытое приложение, гость/вошедший, битый код) и каждый сценарий покрыт тестом,
а не только логикой; решение не заводить таблицу «ссылка→экран» и переиспользовать `go_router`
для сопоставления — самое чистое из возможных на этом этапе; `ref.read` vs `ref.watch` в
`initialLocation` разобран и подтверждён отсутствием гонки; удаление `ComingSoonView` полное, без
хвостов.

Главный риск — оба замечания косметические (устаревшая ссылка на переименованную функцию в
комментарии, иконка «поделиться» у кнопки «скопировать»), блокеров для мержа нет.

Что проверено: весь диф этапа прочитан целиком (не только хунки) — `app_config.dart`,
`app_router.dart`, `app_routes.dart`, `core/deeplinks/deep_link.dart` (новый), `fantasy_screen.dart`,
`league_card.dart`, `coming_soon_view.dart` (удаление), три ARB, `AndroidManifest.xml`,
`Info.plist`, `README.md`, все изменённые/новые тесты; прогнаны `flutter analyze` (0) и
`flutter test` (419 passed / 1 skipped); сверено с эталоном дедупа этапов 1–7; проверен радиус
изменённых общих файлов (роутер, конфиг) на предмет побочных экранов.
