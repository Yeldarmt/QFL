# i18n-sweep — QFL-W11, этап 1 «Экран трансферов»

Механизм: ARB (`mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb`), шаблон — kk
(`l10n.yaml`), класс генерируется `flutter gen-l10n`, недостающий в локали
ключ — ошибка сборки (`untranslated-messages-file`), не тихий фолбэк.

## Область проверки

`git diff ae0c152` + 6 неотслеживаемых новых файлов:
- `mobile/lib/features/fantasy/transfers_screen.dart`
- `mobile/lib/features/fantasy/data/transfer_diff.dart`
- `mobile/lib/features/fantasy/widgets/{transfers_header,transfer_confirm_sheet,header_fact,squad_view_switch}.dart`

Плюс изменённые: `fantasy_screen.dart`, `squad_summary_providers.dart`,
`player_panel_sheet.dart`, `squad_field.dart`, `squad_rows.dart`,
`team_header.dart`, `app_router.dart`, `app_routes.dart`, три ARB-файла,
`arb_completeness_test.dart`, два widget-теста.

## Результат

Хардкода пользовательского текста, склейки, динамических ключей и ручной
плюрализации в новых/изменённых файлах не найдено. Таблица находок пустая —
ничего не найдено ни по одному из шести классов:

| # | Находка | file:line | Класс | Предлагаемый ключ / фикс |
|---|---------|-----------|-------|--------------------------|
| — | не найдено | — | — | — |

## Что смотрел

- Все `Text(...)`, `tooltip:`, `Semantics(label: ...)` в 6 новых файлах и в
  диффе 8 изменённых — везде `AppL10n.of(context).<key>`, литералов на экране
  нет (`transfers_screen.dart`, `transfers_header.dart`,
  `transfer_confirm_sheet.dart`, `header_fact.dart`, `squad_view_switch.dart`,
  `squad_field.dart:849-869` цена слота, `squad_rows.dart:211-628` цена в
  строке).
- `transfer_diff.dart` — чистая работа с данными (дифф множеств id + сортировка
  по линии/фамилии), пользовательских строк не несёт вовсе.
- Деньги: все места форматирования цены и бюджета идут через
  `Money.parse(...).format(l10n.localeName)` или `Money.format(locale)` с
  явной локалью экрана — `transfers_header.dart:116`, `squad_field.dart:856,860`,
  `squad_rows.dart:614,618`, `transfer_confirm_sheet.dart:170`. Голого
  `Intl`/`toLocaleString` без локали не добавлено.
- Плюрализация: новый код использует уже существующий ICU-плюрал
  `fantasyTransfersMade`/`fantasyTransferCost` (не менялись в этом этапе,
  корректно определены в ARB с формами `one/few/many/other` для ru, `one/other`
  для en, вырожденный `one/other` (одинаковые) для kk — верно: числительное в
  казахском не требует множественного числа существительного). Ручной
  плюрализации (`n == 1 ? ... : ...`) не добавлено.
- Динамические ключи (`t('...' + var)`) — не встречены; все обращения к
  `AppL10n` — прямые вызовы геттеров/методов по литеральному имени.
- Склейка перевода из кусков (`t(a) + b + t(c)`) — не встречена; там, где
  строка составная (цена + разделитель, счёт и т.п.), разделитель как раньше
  живёт внутри самого ARB-шаблона (см. `leagueSeasonSummary`,
  `fantasySquadCount` — не менялись этим этапом).
- Подписи для скринридера: новый `fantasySlotPriceSemantics` встроен в тот же
  паттерн `Semantics(label: ...) → ExcludeSemantics(child: Text(...))`, что и
  существующий `fantasySlotSemantics`/`fantasyBenchOrderSemantics`, и находится
  внутри `MergeSemantics` слота/строки (`squad_field.dart:719`,
  `squad_rows.dart:165`) — цена мержится в один узел с фамилией/амплуа/
  повязкой/очередью замены, а не читается отдельным узлом мимо контекста.
- Удалённый ключ `fantasyTransferSummary` — не осиротевший хвост: убран
  синхронно из всех трёх ARB, из `arb_completeness_test.dart` (список
  намеренных kk/ru совпадений) и из места использования
  (`team_header.dart:_priceOf`, тоже удалено вместе с обёрткой `_Fact` →
  заменена на переиспользуемый `HeaderFact`). Проверено `grep` — упоминаний не
  осталось нигде в `lib/`.
- `mobile/test/core/l10n/arb_completeness_test.dart` прогнан
  (`flutter test test/core/l10n/arb_completeness_test.dart`) — все 4 теста
  прошли, включая «русская и английская локали переведены, а не скопированы»:
  ни одно из 16 новых значений kk не совпадает буквально с ru или en, поэтому
  добавлять новые ключи в список намеренных совпадений (`copied.difference`)
  не требуется.

## Полнота локалей

Все 16 новых ключей (`transfersTitle`, `transfersCostLabel`,
`transfersCostFree`, `transfersNoTeamTitle`, `transfersNoTeamBody`,
`transfersNoSquadTitle`, `transfersNoSquadBody`, `transfersGoToSquad`,
`transfersNext`, `transfersConfirmTitle`, `transfersLeaving`,
`transfersJoining`, `transfersCostExplained`, `transfersConfirmCancel`,
`transfersConfirmApply`, `fantasySlotPriceSemantics`,
`fantasyPanelGoToTransfers`) присутствуют во всех трёх файлах с непустыми,
взаимно различающимися переводами. Удалённый ключ `fantasyTransferSummary`
убран из всех трёх локалей синхронно — «висячих» переводов не осталось.

- kk: +16 ключей (все с `@description` — тест «шаблонная локаль описывает
  каждый ключ» проходит)
- ru: +16 ключей, −1 (`fantasyTransferSummary`)
- en: +16 ключей, −1 (`fantasyTransferSummary`)

Плейсхолдеры (`{penalty}` в `transfersCostExplained`, `{price}` в
`fantasySlotPriceSemantics`) без `@`-метаданных (типов) в en/ru — это не
отклонение этого этапа: в проекте уже есть 15 более старых ключей с простыми
(не-plural) плейсхолдерами без `@`-блока в en/ru (`roundLabel`, `matchScore`,
`dataAsOf`, `eventAssist` и т.п.) — шаблон kk несёт типы, `gen-l10n` их не
требует от нешаблонных локалей. Не флагую.

## Качество казахского и согласованность терминов

- Казахский как шаблон описан для каждого нового ключа осмысленным
  `@description` со ссылкой на решение kickoff/снимок — соответствует
  практике остального словаря.
- Термины согласованы с уже существующими ключами фэнтези: «Трансферлер»
  совпадает по корню с `fantasyTransfersLabel`; «Құрамға өту» /
  «Трансферлерге өту» держат уже принятый паттерн «переход, а не действие»
  (как объясняет комментарий в `player_panel_sheet.dart`); цена слота
  («Бағасы: {price}») использует тот же корень, что и `fantasyBudgetLabel`/
  `transfersCostLabel`.
- Единственное расхождение, которое стоит показать заказчику/носителю (уже
  открытый вопрос §12 проекта про два термина-заимствования): кнопка отмены
  листа подтверждения `transfersConfirmCancel` = «Бас тарту», тогда как для
  того же действия «отменить, не применяя» в словаре уже есть устоявшийся
  термин `fantasyCancelSelection` = «Болдырмау» (ru у обоих одинаково —
  «Отмена»). Оба слова корректны по-казахски для разных оттенков «отмены»
  («Болдырмау» — не делать/аннулировать выбор, «Бас тарту» — отказаться/не
  соглашаться), и решение может быть намеренным (лист подтверждения ближе к
  «отказу подтвердить», чем к «отмене выбора»), но раз в словаре уже два слова
  для практически одного смысла — стоит явное решение, а не молчаливое
  расхождение. Не блокирую, довожу до сведения оркестратора/ревьюера.

## Осознанно не переводится

- Существующие «нейтральные» строки (`matchScore`, `fantasySquadCount`,
  `leagueSeasonSummary` и т.п. из белого списка `arb_completeness_test.dart`)
  этот этап не трогает — упомянуты только как объяснение, почему у них
  разделитель живёт в ARB, а не как новые находки.
- Тестовые литералы в `player_panel_test.dart` и
  `transfers_and_chips_test.dart` (например, `find.text('Трансферлер')`,
  `find.byTooltip('Трансферлер')`) — это тестовый код, сверяющий отрендеренную
  kk-копию, а не пользовательский хардкод в продакшен-виджетах; вне области
  чекера по смыслу скилла.

## Итог

Хардкода нет, локали полны и синхронны (подтверждено тестом), динамических
ключей и склейки не заведено, форматирование денег и плюрализация идут через
принятые в проекте механизмы (`Money.format(locale)`, ICU plural в ARB),
подписи для скринридера у новой цены слота корректно вписаны в существующий
`MergeSemantics`-паттерн. Единственный пункт к вниманию — расхождение термина
«отмена» между kk-ключами `transfersConfirmCancel` и `fantasyCancelSelection`
(раздел выше), решение не критично блокирующее.
