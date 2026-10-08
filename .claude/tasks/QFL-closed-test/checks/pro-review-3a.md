# pro-review этап 3a (stage mode, база HEAD, 20 файлов + 3 untracked)

Вердикт: Approve with comments.

## Находки
- 🟠 backend/apps/devices/delivery.py:304 — проводка `channel_id=android_channel(category)` в `_send` не покрыта тестом: удаление строки оставляет весь набор зелёным (тесты test_devices_fcm.py:216-260 собирают PushMessage руками). Фикс: в tests/test_devices_delivery.py (там уже `sender.sent[0].urgent`) параметризованно по категориям проверить `sender.sent[0].channel_id`.
- 🟠 mobile/test/features/fantasy/squad_field_test.dart (группа AC-3a.4, проверка подписей скамейки) — не доказывает половину критерия: в тестовом шрифте Ahem все четыре подписи переносятся (замер: все PositionLabel 76x28), т.е. равенство высот тривиально; и мерится естественный размер PositionLabel, а не ячейка. Фикс: ширина 412 dp (gk умещается в 1 строку, «Жартылай қорғаушы» — в 2) и сравнивать высоты/верх ячеек подписей (SizedBox-предок), либо проверять, что в наборе есть и 1-, и 2-строчная подпись.
- 🟡 backend/apps/devices/push_categories.py:75 — комментарий ссылается на несуществующий `push_channels.dart`; файл — `mobile/lib/core/push/notification_channels.dart`.
- 🟡 mobile/lib/features/fantasy/widgets/squad_field.dart:1089 — многословная фамилия, где одно из слов шире карточки, всё равно рвётся по буквам (ветка wraps). Редкий случай, для AC-3a.2 (одно слово) не нарушение.
- ⚪ match_screen.dart:45-55 — если провайдер существует, но ещё в build (кеш + фоновый refresh из loadCacheFirst), уходят два параллельных fetch; последний ответ перезаписывает — безвредно, но возможна запись более старого ответа поверх нового. Не чинить без нужды.

## Проверено без замечаний
- IntrinsicHeight (squad_field.dart:455-473, 612-632): 4 линии + 2 ряда скамейки, по ~5 карточек, внутри нет LayoutBuilder (он снаружи, :451/:578), Stack с Positioned интринсики не ломает; стоимость — двойной проход на ~6 рядов, приемлемо. Холст шеринга имеет свой `_Line` (squad_share_card.dart:98) без `_FillHeight` — Expanded там не используется; компактная карточка — FittedBox в одну строку. Сбор состава (assembly_field) без fill.
- navigateFromPush (push_navigation.dart:16-24): redirect роутера синхронный, `go` затем `push` корректен на холодном старте (openings подписаны до start(), push_host.dart:39-45); повторный пуш — `go('/matches')` сбрасывает стек до одного уровня, затем один push: стек не копится. Побочно: экран открытого матча пересоздаётся (даёт AC-3a.6).
- Каналы: MainActivity.kt:29-41 — API<26 return, повторный createNotificationChannel обновляет только имя, ошибки Dart-стороны: PlatformException/MissingPluginException гасятся (notification_channels.dart:60-66); вызов при смене локали (push_host.dart:48-64). Манифест: default channel qfl_match.
- ARB: kk — шаблон с @-метаданными для matchLiveStatusLine/timelineEmptyLiveBody/pushChannel*; en/ru значения есть; matchMinute по-прежнему используется (timeline/lineups/card).
- Дубли с replay-файлами backend: пересечений нет.

## AC
- AC-3a.1 — PASS по коду: IntrinsicHeight+stretch+Expanded-полоса (squad_field.dart:455-473, 1040-1068); рантайм — пользователь.
- AC-3a.2 — PASS по коду: FittedBox.scaleDown для одного слова (squad_field.dart:1099-1109); рантайм — пользователь.
- AC-3a.3 — PASS по коду: два ряда с общей шириной, подписи в IntrinsicHeight (squad_field.dart:595-633); рантайм — пользователь.
- AC-3a.4 — PARTIAL: линия доказана (test squad_field_test.dart:~955-975, Килама Килама > 1.5x Сатанов, равные высоты), скамейка — тест не различает (см. 🟠).
- AC-3a.5 — PASS по коду: push_navigation.dart:16-24 + push_host.dart:73-80, тест push_navigation_test.dart:16-34; рантайм — пользователь.
- AC-3a.6 — PASS по коду: match_screen.dart:45-55 + тест match_screen_test.dart «повторное открытие».
- AC-3a.7 — PASS: match_header.dart:33-37,59-82; ARB kk app_kk.arb:588-607 («Матч жүріп жатыр — …»), ru/en аналогично; тест match_screen_test.dart (16′ · Идёт, live-текст пустой ленты).
- AC-3a.8 — PASS по коду: MainActivity.kt:34-39 HIGH/DEFAULT, имена из ARB; рантайм dumpsys — пользователь.
- AC-3a.10 — PASS: flutter analyze «No issues found», flutter test +715 ~1 skipped (прогнано).
- AC-3a.11 — PARTIAL: сборка сообщения и тест на каждую категорию есть (fcm.py:142-146, test_devices_fcm.py:216-243, ANDROID_CHANNELS полнота :245); проводка delivery.py:304 не покрыта (см. 🟠).
