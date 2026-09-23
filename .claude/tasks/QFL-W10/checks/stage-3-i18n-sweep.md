# i18n sweep — QFL-W10, этап 3 «Карточка места на поле по раскладке FPL»

Механизм: mobile ARB (`flutter gen-l10n`), шаблон `app_kk.arb`, локали kk/ru/en (`.claude/pipeline.config.md`, поле `i18n`).

База сравнения: `git diff 1ce0959 -- mobile/` + untracked:
- `mobile/lib/core/widgets/club_kit.dart`
- `mobile/lib/features/fantasy/data/round_opponents.dart`
- `mobile/lib/features/fantasy/data/round_opponent_label.dart`

## Находки

Ничего не найдено. Диф чист: новая пользовательская копия (строка соперника «{club} (Ү/Қ)» и её озвучка) целиком идёт через ARB, склейки и хардкода нет.

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|---------------------------|
| — | находок нет | — | — | — |

## Что смотрел

- `mobile/lib/features/fantasy/data/round_opponent_label.dart:17-31` — `label()`/`semanticsLabel()` целиком отдают текст через `l10n.fantasySlotOpponentHome/Away(name)` и `...HomeSemantics/AwaySemantics(name)`. Имя клуба — единственный интерполируемый параметр (`{club}`), подставляется как есть, без конкатенации с переведёнными кусками.
- `mobile/lib/features/fantasy/widgets/squad_field.dart:813-843` — рендер строки соперника: `Text(opponent.label(l10n))` + `Semantics(label: opponent.semanticsLabel(l10n))`. Разделитель между двумя соперниками сдвоенного тура — не строка, а `Wrap(spacing: AppSpacing.xs)`, то есть визуальный/раскладочный, а не текстовый — под критерий «склейка» не попадает.
- `mobile/lib/core/widgets/club_kit.dart` — пользовательского текста нет вообще (картинка формы либо заливка цветом), ничего флагать нечего.
- `mobile/lib/features/fantasy/data/round_opponents.dart` — чистая структура данных (`Opponent`, `RoundOpponents`), о языке не знает, текста не производит — соответствует комментарию в `round_opponent_label.dart` о разделении структуры и подписи.
- `mobile/lib/features/fantasy/my_team_providers.dart`, `fantasy_screen.dart`, `squad_share_button.dart`, `squad_share_card.dart`, `app_spacing.dart`, `config_provider.dart` — только проброс данных/провайдеров/констант отступов, пользовательских строк не добавляют.
- Все `.arb`-файлы: `app_kk.arb:994-1029`, `app_ru.arb:237-272`, `app_en.arb:237-272` — четыре ключа (`fantasySlotOpponentHome`, `fantasySlotOpponentAway`, `fantasySlotOpponentHomeSemantics`, `fantasySlotOpponentAwaySemantics`) присутствуют во всех трёх локалях, с одинаковым набором `placeholders.club: String` и непустым `description`.
- Тесты (`squad_field_test.dart`, `share_cards_test.dart`) — строки внутри `testWidgets(...)` и фикстур (`'Қайрат'`, `'АСТ'`, `'Ордабасы'`) — это тестовые данные и описания тестов, не пользовательская копия рантайма; не флагаю по правилу «внутренние идентификаторы / тестовые данные не флагать».
- Полный диф на предмет форматирования без локали (`Intl.*`, `toLocaleDateString` и т.п.), ручной плюрализации и динамической склейки ключей (`t('...' + x)` / `l10n['...']`) — в этапе таких конструкций нет; строка соперника собирается ровно двумя литеральными вызовами (`...Home`/`...Away`) с ветвлением по `isAway`, не строкой ключа.

## Проверка казахских глифов (новые строки)

- `fantasySlotOpponentHome` (kk): `"{club} (Ү)"` — Ү (ubar u) на месте, соответствует «үйде» (дома) из description.
- `fantasySlotOpponentAway` (kk): `"{club} (Қ)"` — Қ (qa) на месте, соответствует «қонақта» (в гостях).
- `fantasySlotOpponentHomeSemantics` (kk): `"{club} командасымен үйде"` — ү, і читаемы.
- `fantasySlotOpponentAwaySemantics` (kk): `"{club} командасымен қонақта"` — қ, ң... (ң нет в этой строке, но қ и а корректны, глифы не побиты, не заменены на `?`/`□`).
- Совпадает с тестовым ожиданием в диффе: `find.text('АСТ (Қ)')` для away, `find.text('АСТ (Ү)')` для home (`squad_field_test.dart`) — код и словарь между собой согласованы, не только словарь сам по себе.

## Сводка по языкам

- kk (шаблон): +4 ключа (`fantasySlotOpponentHome`, `fantasySlotOpponentAway`, `fantasySlotOpponentHomeSemantics`, `fantasySlotOpponentAwaySemantics`)
- ru: +4 ключа, тот же набор
- en: +4 ключа, тот же набор
- Расхождений между языками нет, осиротевших/неиспользуемых ключей нет — все четыре реально читаются из `round_opponent_label.dart`.

## Осознанно не переводится

- Буква в скобках (kk `Ү`/`Қ`, ru `Д`/`Г`, en `H`/`A`) — часть переведённой строки самого ключа (`{club} (Ү)` и т.д.), не отдельный хардкод: подобрана по языку внутри ARB, а не в коде.
- Название клуба в подписи (`club.shortName ?? club.name`) — по постановке этапа приходит с бэкенда уже на языке запроса (`name` локализуется на сервере), в клиентском ARB не участвует; это осознанное разделение ответственности, а не пропуск.
- Кавычки-ёлочки «{club}» в ru/en semantics-строках — типографский выбор перевода, не разбивка на конкатенацию (сама строка — один ключ с одним плейсхолдером).
