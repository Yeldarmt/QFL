# i18n-sweep — QFL-W7, этап 8 «Шеринг состава и результата тура картинкой»

Механизм: ARB `mobile/lib/l10n/arb/app_{kk,ru,en}.arb`, шаблон — kk (`l10n.yaml`), генерация `flutter gen-l10n` (не коммитится, сгенерированный код проверен как источник истины по факту, а не как код на ревью).

База: `git diff 4310a68 -- mobile` + untracked `mobile/lib/core/share/`, `mobile/lib/features/share/`, `mobile/lib/features/fantasy/widgets/points_line.dart`, `mobile/test/features/share/`, `mobile/test/support/fake_share.dart` (прочитаны с диска).

## Находки

Находок нет. Ниже — что смотрел и почему не флагую.

| # | Область | Класс | Вывод |
|---|---------|-------|-------|
| — | `features/share/widgets/{share_card,squad_share_card,round_share_card}.dart` — текст НА холсте (шапка, подвал, слагаемые, подпись капитана/фишки/ранга) | хардкод | Весь текст идёт через `AppL10n.of(context)` (`appTitle`, `roundLabel`, `pointsTotal`, `pointsPlayerPoints`, `pointsCaptainBonus`, `fantasyCaptain(Short)`, `pointsChipPlayed`, `pointsTransferCost`, `ruleManualAdjustment`, `pointsRank`) либо доменными данными (фамилия, название команды/клуба) — не находка. Единственный буквальный литерал в вёрстке — `l10n.appTitle`, и это явно прокомментировано как «имя продукта берётся из локали, а не пишется в вёрстке» |
| — | `features/share/{squad_share_button,round_share_button}.dart`, `core/share/{share_service,share_channel,card_renderer,share_providers}.dart` | хардкод | Пользовательских строк нет: тултип — `l10n.shareAction`, подписи — `l10n.shareSquadCaption/shareRoundCaption`, ошибка — `l10n.shareFailed`. Имена файлов (`qfl-squad-25.png`, `qfl-round-25.png`) не показываются пользователю — не находка (см. задание) |
| — | `features/fantasy/widgets/points_line.dart` | хардкод | Принимает `title`/`value` строками снаружи (то же самое, что было в приватном `_Line` до рефакторинга в `PointsLine`), сам текста не несёт |
| — | `features/leagues/widgets/league_card.dart` — `_ShareInviteButton` | хардкод | Тултип `l10n.leagueShareInvite`, ошибка `l10n.shareFailed` — оба из ARB |
| — | `core/football/points_format.dart` | формат без локали | `signedPoints`/`plainPoints` — оба через `NumberFormat(...)`/`NumberFormat.decimalPattern(locale)` с явным `locale` из `l10n.localeName`; вызовы в `round_share_card.dart` и `round_summary.dart` передают `locale` явно — не находка |
| — | `shareRoundCaption(round, points)` ICU | плюрализация / согласованность формата | Плейсхолдер `points` — `"type": "int", "format": "decimalPattern"` — идентично в kk/ru/en; сгенерированный `app_l10n_ru.dart` подтверждает `NumberFormat.decimalPattern(localeName)` (не хардкод локали). `round` — простой `int` без формата, тоже одинаково в трёх файлах. Ручной плюрализации ни в интерполяции, ни рядом нет |
| — | Переименование `leagueCopyInvite` → `leagueShareInvite`, удаление `leagueInviteCopied` | неполная локаль | Оба изменения выполнены синхронно во всех трёх ARB (kk/ru/en); в коде и тестах не осталось ссылок на старые ключи (`grep leagueCopyInvite\|leagueInviteCopied` — пусто) |
| — | Новые ключи `shareAction`, `shareSquadCaption`, `shareRoundCaption`, `shareFailed` | неполная локаль | Присутствуют и совпадают по числу/типу плейсхолдеров во всех трёх ARB, использованы в коде, «осиротевших» (объявлен, но не используется) не найдено |
| — | Динамическая склейка ключей (`t('...' + x)`) | динамический ключ | Не встречается — все обращения к `AppL10n` статические геттеры/методы |
| — | Склейка перевода из кусков (`t(a) + x + t(b)`) | склейка | Не встречается; интерполяция везде через ICU-плейсхолдеры генератора |
| — | Казахские глифы ә ғ қ ң ө ұ ү һ і | критерий приёмки | Подтверждены и в ARB (`бөлісу`, `құрамым`, `қорытындысы`, `ұпайы`), и в тесте `share_cards_test.dart:257` — явная проверка `find.text('Тур қорытындысы')`, `'Ойыншылар ұпайы'` и т.п. на холсте |
| — | `mobile/pubspec.yaml` комментарий, doc-комментарии в `.dart` | лог/докс | Комментарии разработчика — не пользовательская копия, не флагуются |

## Сводка по языкам

- kk (шаблон): +7 ключей (`leagueShareInvite` замена, `shareAction`, `shareSquadCaption`, `shareRoundCaption`, `shareFailed`), −1 (`leagueInviteCopied`), 0 недостающих
- ru: то же самое зеркально — +5 новых/переименованных, −1 удалённый, 0 недостающих
- en: то же самое — +5, −1, 0 недостающих
- Три локали строго синхронны по набору ключей и по типам/форматам плейсхолдеров нового текста этапа

## Осознанно не переводится

- Имена файлов вложений (`qfl-squad-25.png`, `qfl-round-25.png`) — техническая метаданная вложения, пользователю не показывается (явно оговорено в задании).
- `appTitle` = «QFL» на холсте — бренд, не переводится ни в одной локали (уже так было до этапа); единственное, что важно — что строка всё равно взята из ARB, а не зашита в `share_card.dart`.
- Тестовые фикстуры (`_player`, `_squad`, doc-комментарии) — тестовые данные и код разработчика, не пользовательская копия.

## Итог

Хардкод — 0, неполная локаль — 0, динамический ключ — 0, формат без локали — 0, склейка — 0, ручная плюрализация — 0. Этап чист по i18n.
