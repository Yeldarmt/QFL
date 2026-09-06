# QFL-W7 · этап 8 «Шеринг состава и результата тура картинкой» — dead-code

База сравнения: `git diff 4310a68 -- mobile` + неотслеживаемые новые файлы
(`mobile/lib/core/share/`, `mobile/lib/features/share/`,
`mobile/lib/features/fantasy/widgets/points_line.dart`,
`mobile/test/features/share/`, `mobile/test/support/fake_share.dart`).

## Итог

**0 удалить / 0 под вопросом.** Осиротевших символов, файлов, ключей ARB или
недостижимых веток, образовавшихся из-за этого этапа, не найдено.

## Что проверено (по каждому заявленному замещению)

1. **`_copyInvite` → `_ShareInviteButton`**
   (`mobile/lib/features/leagues/widgets/league_card.dart`).
   - `_copyInvite` как символ удалён полностью, второе вхождение имени не
     осталось: `grep -rn "_copyInvite\b"` по всему репо — 0 в коде (есть только
     в исторических отчётах `.claude/tasks/QFL-W6/*`, `.claude/tasks/QFL-W7/FEATURE-MAP.md` — это журнал, не код).
   - `Icons.link` (старая иконка) убрана вместе с блоком, новой ссылки на неё
     нет — `grep -rn "Icons.link"` в `mobile/lib` не находит.
   - `flutter/services.dart` (`Clipboard`) в файле **остаётся нужным**: соседний
     `_copy` (строка 138) по-прежнему кладёт код в буфер и использует
     `Clipboard.setData` — импорт живой, не мёртвый. Проверено чтением файла
     целиком (`league_card.dart:1-178`) и `flutter analyze` (0 замечаний, в т.ч.
     `unused_import` не сработал бы).
   - Новый `_ShareInviteButton` использует `shareServiceProvider` из
     `core/share/share_providers.dart` — цепочка `_share → shareServiceProvider
     → ShareService.shareText → ShareChannel.shareText` прослежена по файлам,
     разрывов нет.

2. **ARB-ключи `leagueCopyInvite` / `leagueInviteCopied`** (удалены из
   kk/ru/en).
   - `grep -rn "leagueCopyInvite\|leagueInviteCopied" --include="*.dart"
     --include="*.arb" .` по всему монорепо — 0 совпадений в коде и в ARB.
     Совпадения есть только в `.claude/tasks/QFL-W6/*` и
     `.claude/tasks/QFL-W7/{FEATURE-MAP,STAGES}.md` — это журналы предыдущих
     этапов/чекеров, не источник для генерации, трогать не нужно.
   - Три локали синхронны: `leagueShareInvite` встречается по 2 раза (ключ +
     `@ключ`) в каждом из `app_en.arb`/`app_ru.arb`/`app_kk.arb`; новые ключи
     `shareAction`/`shareSquadCaption`/`shareRoundCaption`/`shareFailed` — по 8
     раз суммарно (4 ключа × ключ+`@ключ`) в каждом файле. Ни один не забыт ни
     в одной локали.
   - Генерируемый `mobile/lib/l10n/app_l10n*.dart` в область поиска не брал —
     produced-код, как указано в задаче.
   - Все новые ключи имеют call-site: `l10n.leagueShareInvite`
     (`league_card.dart:164`), `l10n.shareAction`
     (`squad_share_button.dart:39`, `round_share_button.dart:28`),
     `l10n.shareSquadCaption` (`squad_share_button.dart:69`),
     `l10n.shareRoundCaption` (`round_share_button.dart:48`), `l10n.shareFailed`
     (`squad_share_button.dart:73`, `round_share_button.dart:51`,
     `league_card.dart:175`).

3. **`_Line` (приватный, `round_summary.dart`) → `PointsLine`**
   (публичный, `features/fantasy/widgets/points_line.dart`).
   - Старый приватный `_Line` из `round_summary.dart` удалён целиком (был
     `_Line` в диапазоне строк 153-181 до правки) — `grep -rn "\b_Line\b"
     mobile/lib mobile/test` находит только не связанный с ним одноимённый
     приватный класс в `features/share/widgets/squad_share_card.dart` (своя
     реализация «линии поля» на карточке шеринга, другая сигнатура полей:
     `players/captainId/viceCaptainId/catalog`) — это не осиротевший символ, а
     новый класс с тем же частным именем в другом файле; конфликта имён нет,
     т.к. оба `_Line` приватны своим библиотекам.
   - `PointsLine` используется в 6 местах `round_summary.dart` (было 6 `_Line`
     до правки — сходится один в один) и в 6 местах
     `features/share/widgets/round_share_card.dart` — новый потребитель,
     подтверждающий, зачем класс сделан публичным.
   - Импорт `points_line.dart` в `round_summary.dart` и `round_share_card.dart`
     — оба используют символ, не мёртвый импорт.

4. **Новые файлы `core/share/*`, `features/share/*`,
   `test/features/share/*`, `test/support/fake_share.dart`.**
   - Каждый файл имеет минимум одного потребителя в дифе: `card_renderer.dart`
     ← `share_providers.dart`/`fake_share.dart`; `share_channel.dart` ←
     `share_providers.dart`/`share_service.dart`/`fake_share.dart`;
     `share_service.dart` ← `share_providers.dart`/`squad_share_button.dart`/
     `round_share_button.dart`; `share_card.dart` ←
     `squad_share_card.dart`/`round_share_card.dart`/`squad_share_button.dart`/
     `round_share_button.dart`; `squad_share_card.dart`/`round_share_card.dart`
     ← соответствующие кнопки; `squad_share_button.dart` ←
     `fantasy_screen.dart`; `round_share_button.dart` ← `points_screen.dart`.
   - `FakeCardRenderer`/`FakeShareChannel` (`test/support/fake_share.dart`)
     используются в `test/features/share/share_flow_test.dart` и
     `test/features/leagues/leagues_test.dart` (`shareChannelProvider.overrideWithValue`).

## Дополнительная проверка (кросс-чек статики)

- `flutter analyze` (very_good_analysis, baseline 0) — **0 замечаний**, в т.ч.
  по всей новой/изменённой области этапа. Ловит unused_import,
  unused_element/unused_field для приватных символов — ничего не всплыло.
- `flutter test test/features/share test/features/leagues` — **26 passed**,
  включая новый тест «в буфер приглашение больше не кладётся»
  (`leagues_test.dart`), фиксирующий именно то поведенческое отличие, которое
  ввёл этот этап.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- `flutter/services.dart` (`Clipboard`) в `league_card.dart` — используется
  соседней кнопкой `_copy` (копирование одного кода), не относится к
  замещённой `_copyInvite`.
- Приватный `_Line` в `features/share/widgets/squad_share_card.dart` — новый,
  не тот `_Line`, что удалён из `round_summary.dart`; другая сигнатура, другая
  ответственность (сетка позиций на поле, а не строка «подпись — число»).
- Упоминания `leagueCopyInvite`/`leagueInviteCopied`/`_copyInvite` в
  `.claude/tasks/QFL-W6/checks/*`, `.claude/tasks/QFL-W7/FEATURE-MAP.md`,
  `.claude/tasks/QFL-W7/STAGES.md` — исторический журнал пайплайна, не код и
  не ARB; фиксирует, что было ДО этапа 8, трогать не входит в область чекера.
