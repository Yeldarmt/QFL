# Dead code — QFL-W9, финальный проход по всей ветке

База сравнения: `git diff 42b7f0a...HEAD` (merge-base с `main`), семь коммитов
(`c1e03b1`…`2cfa693`). Цель — не пере-проверять то, что уже чисто прошло постадийные
dead-code-чекеры (этапы 2,3,5,6,7 — все «чисто»/«починено»), а искать сирот, видимых
**только в сумме недели**: символ живёт в диффе одного этапа и теряет последнего
вызывающего в диффе более позднего этапа.

## Итог

**1 удалить / 0 под вопросом.**

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | Параметр `isRasterized: true` виджета `ClubLogo` (сам параметр и ветка `webHtmlElementStrategy: WebHtmlElementStrategy.never`) | `mobile/lib/core/widgets/club_logo.dart:28,57,79-81` | Параметр существовал ДО недели (в `42b7f0a` уже был) и был рассчитан ровно на один сценарий — `squad_share_card.dart` рисовал логотип клуба на холсте шеринга и просил `isRasterized: true`, чтобы web-рендерер не терял картинку в растре. Этап 5 этой недели переписал `SquadShareCard`: логотип клуба ушёл с холста совсем (клуб виден цветом формы, `SquadSlot` вместо своей вёрстки с `ClubLogo`) — и вместе с ним ушёл единственный вызывающий, передававший `true`. Сейчас параметр компилируется и работает (default `false`), но ветка `true` недостижима нигде в приложении. | `git show 42b7f0a:mobile/lib/features/share/widgets/squad_share_card.dart \| grep isRasterized` → был единственный `isRasterized: true` в репо (кроме описания параметра). `grep -rn "ClubLogo(" mobile/lib mobile/test` → 9 живых вызывающих (`standings_table.dart`, `team_screen.dart`, `player_screen.dart`, `team_list.dart`, `league_card.dart`, `match_header.dart`, `match_card.dart`, `club_sheet.dart`, + 5 тестов в `club_logo_test.dart`) — ни один не передаёт `isRasterized`. `grep -rn "isRasterized" mobile/lib mobile/test` → все совпадения либо в `club_logo.dart`/`player_avatar.dart` (определения), либо `PlayerAvatar`/`SquadSlot` (другой параметр, тот используется — `squad_share_card.dart:115` передаёt `true` именно туда, не в `ClubLogo`). | Высокая — факт недостижимости подтверждён исчерпывающим перебором всех вызывающих; решение удалять или оставить — на усмотрение автора: STAGES.md (журнал 2026-09-21, п.2) отмечает, что холст шеринга «на W10 всё равно переделывается» под изображение формы, то есть параметр может понадобиться следующей неделе для нового рендера, а может и нет — это продуктовое решение, не техническое. |

## Что смотрел системно (по подсказкам задачи) и не нашёл проблем

1. **`PatchedTeamName` и всё, что могло остаться.** Убран в `2410d37` целиком за один
   коммит: DTO-класс `mobile/lib/api/models/patched_team_name.dart` (файл физически
   удалён), параметр в `v1_client.dart`, упоминание в комментарии
   `profile_repository.dart`. `grep -rln "PatchedTeamName\|patched_team_name" mobile/lib
   mobile/test` — 0 совпадений. Barrel `api/export.dart` не реэкспортирует. Замена —
   `PatchedTeamProfile`, используется в 4 живых местах (`my_team_repository.dart`,
   `v1_client.dart`, генератор `.g.dart`/`.freezed.dart`). Только исторические упоминания
   остались в архиве прошлых недель (`.claude/tasks/QFL-W6/...`) — вне зоны дифа.

2. **Ключи локалей под подписи амплуа, снятые с поля этапом 5.** Диф всех трёх ARB
   (`app_ru/kk/en.arb`) за всю неделю содержит только ДОБАВЛЕННЫЕ ключи — ни одного
   `-  "ключ"` за все 7 коммитов (`git log -p 42b7f0a..HEAD -- <arb> | grep '^-  "'` — 0
   строк во всех трёх файлах). Строка `position.label(AppL10n.of(context))`, убранная
   этапом 5 из подписи линии (`squad_field.dart`, было на строке ~457 до правки),
   использовала ОБЩИЕ ключи `positionGoalkeeper/positionDefender/positionMidfielder/
   positionForward` через `extension PlayerPositionLabel` (`core/l10n/enum_labels.dart`) —
   они пережили этап 5, потому что `position.label` остался вызван в трёх других местах
   (`player_screen.dart:135`, `squad_list.dart:33`, `player_picker_sheet.dart:103`,
   `squad_field.dart:739` — подпись амплуа скринридеру внутри самой карточки места).
   Единственный НОВЫЙ ключ этапа 5, `fantasySlotSemantics`, используется
   (`squad_field.dart:114,737` через `l10n.fantasySlotSemantics(...)`) и покрыт
   `arb_completeness_test.dart` (страж копий разрешил его явным списком).

3. **Токены `AppSizes`/`AppColors` под промежуточные варианты вёрстки.** Пять новых
   токенов `AppSizes` (`playerAvatarRow`, `playerPhotoLarge`, `squadSlot`,
   `squadSlotPhotoRatio`, `squadSlotTrim`) и восемь новых `AppColors.emblem*` плюс
   `pitch`/`pitchLine` — у каждого ≥1 живой `grep -rn "AppSizes\.<токен>\|AppColors\.<токен>"
   mobile/lib mobile/test`. Единственный токен, реально заведённый под промежуточный
   вариант (`AppSizes.playerAvatarSlot` — фиксированный размер фото до перехода на долю
   ширины), уже найден и удалён СОБСТВЕННЫМ dead-code-чекером этапа 5
   (`checks/stage-5-dead-code.md`, п.1) в рамках самой недели — до финального дифа он не
   дожил, `grep -rn "playerAvatarSlot" mobile/` сейчас даёт 0 совпадений.

4. **Неиспользуемые поля контракта: эмблема в `TeamRefSerializer`.**
   `backend/apps/fantasy/serializers.py:270-287` — докстринг сериализатора прямо говорит
   «Таблица лиги эти поля пока не рисует». Подтверждено с обеих сторон:
   - backend: `TeamRefSerializer` используется в `RoundPointsSerializer.team` (строка 477,
     живая — она едет на экран очков и карточку шеринга тура) и
     `LeagueStandingSerializer.team` (строка 610, таблица лиги) — оба сериализатора рабочие,
     орфан не в самом классе, а именно в паре полей `emblem_symbol`/`emblem_color` на
     ПУТИ таблицы лиги.
   - mobile: `grep -rn "emblemSymbol\|emblemColor" mobile/lib/features/standings/
     mobile/lib/features/leagues/` — 0 совпадений; `TeamRef` (сгенерированная Dart-модель)
     нигде не читается вручную вне `api/models/` — 0 совпадений `grep -rln "TeamRef\b"
     mobile/lib | grep -v "/api/models/"`.
   Это НЕ находка этого чекера: она уже осознанно зафиксирована самой командой —
   `STAGES.md` (блок «Ожидают подтверждения», п.1 и журнал 2026-09-21) прямо называет её
   и переносит решение «сузить контракт или нет» на следующую неделю. Дублировать как
   «удалить» здесь было бы неверно — это то самое «осознанно оставлено», а не пропуск.

## Осознанно оставлено (подтверждено живым или отложено решением)

- **`TeamRefSerializer.emblem_symbol` / `.emblem_color` на пути таблицы лиги** — см. п.4
  выше. Задокументировано докстрингом сериализатора и STAGES.md, решение явно перенесено
  на следующую неделю заказчиком.
- **`ClubLogo` целиком** — не сирота: потерял ОДНОГО вызывающего (`squad_share_card.dart`),
  но используется в 8 остальных местах + юнит-тестах. Сирота только параметр `isRasterized:
  true` (находка №1), а не виджет.
- **`PriceCatalog` / `PriceCatalog.empty` / `PriceCatalog.of` / `priceCatalogProvider`** —
  соединение с прайс-листом убрано этапом 5 именно из `SquadShareCard`/
  `squad_share_button.dart` (решение kickoff 5.3: клуб теперь берётся из замороженной
  строки состава, а не из цены), но тип и провайдер живы в 4 остальных местах:
  `squad_summary_providers.dart:33`, `squad_draft_providers.dart:114`,
  `fantasy_screen.dart:322`, `squad_assembly.dart:74`.
- **`PositionRow` (`squad_field.dart:429`)** — из поля и черновика состава этап 5 убрал
  (заменено на `_Pitch`), но остался вызывающий `assembly_field.dart` (экран сбора
  состава, не тронут этой неделей) — используется по назначению.
- **`kit_primary_color`/`kit_secondary_color` (Team, backend+mobile)** — заведены этапом 4,
  дочитаны этапом 5 (`squad_field.dart:602-603`, `parseHexColor(club?.kitPrimaryColor)`) —
  не сироты, контракт задуман и использован в ту же неделю.
- **`SquadRow` / `RoundSquad.rows: list[SquadRow]` (backend, `fantasy/teams.py`)** — новый
  тип, оборачивающий `FantasySquad` вместе с замороженным клубом серии; используется по
  всей цепочке сериализации состава, недостижимых веток в `_squad_rows` не найдено.
- **`writtenNames` в фейковом репозитории теста (`team_emblem_test.dart`)** — было «под
  вопросом» у чекера этапа 7, к финальному дифу уже дочитано двумя `expect` (строки 279,
  348) — не сирота.

## Что смотрел, но не нашёл оснований для находки

- **Недостижимый код в изменённых функциях/build-методах** — прошёл `squad_field.dart`
  целиком (823 строки, все 16 top-level/классовых символов: `SquadEditing`, `SquadField`,
  `_EditableSlot`, `_Notice`, `_EmptySquad`, `slotWidthFor`, `_Pitch`, `_Line`,
  `_PitchMarkings`, `PositionRow`, `_BenchRow`, `SlotHighlight`, `SquadSlot`,
  `_FilledSlot`, `_CaptainArmband`, `_ViceCaptainArmband`) — у каждого приватного класса
  есть живой инстанциирующий вызов в том же файле, у публичных — внешние вызывающие;
  параметры `SquadSlot`/`_FilledSlot` (`highlight`, `onTap`, `width`, `isRasterized`,
  `isCompact`) все читаются в соответствующих `build()`.
- **`squad_list.dart`, `team_header.dart`, `team_emblem_sheet.dart`, `share_card.dart`** —
  прочитаны целиком, лишних импортов/полей/недостижимых веток не найдено; колонка номеров
  игрока, убранная этапом 3, ушла из вёрстки без остатка (`AppSizes.xxl`, на котором она
  держалась, используется в 4 других местах — общий токен, не сирота).
- **frameBuilder-дублирование (этап 7)** — `core/widgets/image_placeholder.dart` подключён
  и в `club_logo.dart:89`, и в `player_avatar.dart:85`; дублей инлайн-версии не осталось.
- **Ассеты** — неделя не добавляла и не убирала файлы-картинки/шрифты (медиа идут ссылкой,
  §11); эмблема рисуется глифами `Icons.*`, ссылок из CSS/манифестов нет (Flutter).
- **Barrel-файлы** (`api/export.dart`) — не реэкспортируют ни один из удалённых символов
  недели.
- **Backend: `audit_media.py`, `stand_media.py`, `seed_mock_media.py`** — новые файлы,
  осиротеть не могут (задача только добавила); использование подтверждено ссылками из
  `STAGES.md`/чеков этапа 1 и 7 как одноразовых/стендовых инструментов, не орфанов.
