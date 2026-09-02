# i18n-sweep — QFL-W6, этап 8 «Диплинк приглашения и возврат стартового экрана на фэнтези»

База сравнения: `git diff 8cc58ce..HEAD` + рабочее дерево (этап не закоммичен).
Механизм: ARB (`mobile/lib/l10n/arb/app_{kk,ru,en}.arb`), шаблон/дефолт — `app_kk.arb`, генерация `flutter gen-l10n` по `mobile/l10n.yaml`. Источник неполноты — `mobile/l10n_untranslated.json`.

## Результат: находок нет

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | не найдено | — | — | — |

Ничего не флагаю. Смотрел:

- `mobile/lib/features/leagues/widgets/league_card.dart` (весь файл) — все три новые строки (`leagueShareInvite` как tooltip, `leagueInviteMessage(code, link)` в `Clipboard.setData`, `leagueInviteCopied` в снеке) идут через `AppL10n.of(context)`, литералов на экран не попадает.
- `mobile/lib/features/fantasy/fantasy_screen.dart` — диф только добавляет `if (ref.watch(sessionProvider))` вокруг уже существующего `IconButton` с `AppL10n.of(context).pointsTitle`; новой копии нет.
- `mobile/lib/core/deeplinks/deep_link.dart` (новый файл) — чистый разбор `Uri`, пользовательского текста и `Intl`/форматирования нет вообще.
- `mobile/lib/core/router/app_router.dart`, `app_routes.dart` — правки в роутинге (`initialLocation`, `redirect`, роут `join/:code`) и в doc-комментариях (по-русски, для разработчиков — не флагаю per правило «служебные/лог-тексты не в счёт»); пользовательских строк не добавлено.
- `mobile/lib/core/config/app_config.dart` — `AppConfig.inviteLinkBase` (`qfl://leagues/join/` / `$-define`) — техническая ссылка своей схемы, не копия.
- `mobile/android/app/src/main/AndroidManifest.xml`, `mobile/ios/Runner/Info.plist` — новый `intent-filter` / `CFBundleURLTypes` со схемой `qfl`; всё содержимое — XML-атрибуты, значения схемы и служебные комментарии, пользовательского текста нет.
- `mobile/lib/features/leagues/join_league_screen.dart` — не тронут этим этапом (не в дифе), проверил только на предмет того, что параметр `code` уже принимался конструктором до этапа 8 — новых строк здесь нет.
- Тесты (`app_router_test.dart`, `points_screen_test.dart`, `leagues_test.dart`, `deep_link_test.dart`) — только тестовые данные и адреса, пользовательской копии нет.
- Динамическая склейка ключей — не встретилась (`t('...' + code)` и подобного паттерна в проекте нет; здесь `l10n.leagueInviteMessage(code, link)` — обычная интерполяция ARB-плейсхолдерами, не склейка).
- `Intl.*`/`toLocaleDateString` — в изменённых файлах не встречается, форматирование дат/чисел этот этап не трогает.
- Ручная плюрализация — не встретилась.

### Отдельно про `leagueInviteMessage` (просили проверить прицельно)

- Плейсхолдеры `{code}` и `{link}` объявлены во всех трёх ARB с `"type": "String"` — согласовано.
- `\n` в исходнике ARB — это управляющий символ JSON, а не текст «\n»: прогнал `flutter gen-l10n` и убедился, что в сгенерированном коде это настоящий перенос строки:
  - en: `'Play with me in QFL! League code: $code\n$link'`
  - ru: `'Играйте со мной в QFL! Код лиги: $code\n$link'`
  - kk: `'QFL-де менімен бірге ойнаңыз! Лига коды: $code\n$link'`
- Код лиги не потерян — стоит в первой строке рядом с подписью на всех трёх языках, ссылка на второй. Это соответствует комментарию в ARB и в `league_card.dart`: ссылка `qfl://…` не кликается в мессенджерах, код — единственный рабочий путь для приглашённого.
- Текст осмыслен на всех трёх языках (не калька): kk использует естественный порядок «QFL-де менімен бірге ойнаңыз! Лига коды: …», а не дословный перевод русской/английской конструкции — грамматика в порядке.
- `leagueInviteCopied` намеренно отличается от `leagueCodeCopied` (разные снеки для разных действий копирования) — это описано в `@leagueInviteCopied` и не является дублем ключа.

## Сводка по языкам

Три ключа добавлены **синхронно** во все три ARB (`leagueShareInvite`, `leagueInviteMessage`, `leagueInviteCopied`), два ключа удалены **синхронно** из всех трёх (`comingSoonTitle`, `comingSoonBody`):

- kk: +3 / −2 (плюс `@`-метаданные к каждому)
- ru: +3 / −2
- en: +3 / −2

`flutter gen-l10n` подтверждает нулевую неполноту: `mobile/l10n_untranslated.json` после генерации — `{}` (как и до этапа).

Удалённые ключи `comingSoonTitle`/`comingSoonBody` проверены на отсутствие остаточных использований — `grep -rn "comingSoon" mobile/lib mobile/test` пуст (сам виджет-заглушка `mobile/lib/core/widgets/coming_soon_view.dart` удалён этим же этапом; это не входит в i18n-sweep, но подтверждает согласованность правки — дубли по мёртвому коду смотрит `dead-code`).

## Осознанно не переводится

- Ничего нового в этом этапе не отнесено к «осознанно не переводится» — весь пользовательский текст, который добавил этап, идёт через ARB и есть во всех трёх языках.
- Схема `qfl://` и путь `leagues/join/<code>` в `AndroidManifest.xml`/`Info.plist`/`AppConfig` — не копия, а протокольные константы (уже отмечено выше), намеренно одинаковы во всех локалях.
