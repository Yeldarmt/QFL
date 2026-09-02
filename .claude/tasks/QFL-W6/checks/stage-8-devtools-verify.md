# QFL-W6 · Этап 8 · devtools-verify — «Диплинк приглашения и возврат стартового экрана на фэнтези»

Дата: 2026-09-02. Dev-сервер: `flutter run -d web-server --web-port=5001` (поднят оркестратором), проверялся по `http://127.0.0.1:5001/?cachebust=verify2#/...`. Ширина 390×844, тёмная тема (единственная).

## Сводка
0 critical / 0 major / 0 minor

Все 7 пунктов чек-листа подтверждены рантаймом, консоль браузера чистая на всём прогоне (guest → login → join-gate → leagues), находок нет.

## Проверено (находок нет)

| # | Элемент | Проверка | Ожидалось | Реально | Где |
|---|---|---|---|---|---|
| 1 | Root-редирект, гость | открытие `/` (bare URL, без hash) с очищенным localStorage | `#/matches` | `#/matches`, экран «Матчтар» | screens/stage-8-verify-01-guest-root-matches.jpeg |
| 2 | Root-редирект, вошедший | открытие `/` после входа `+77010000002` | `#/fantasy` | `#/fantasy`, экран «Фэнтези» с составом | (снапшот, см. ниже) |
| 3a | Шапка «Фэнтези», гость | кнопка-подсказка «Ұпайлар» в шапке | отсутствует | отсутствует (только заголовок «Фэнтези» + гейт «Аккаунт қажет») | screens/stage-8-verify-02-guest-fantasy-header.jpeg |
| 3b | Шапка «Фэнтези», вошедший | кнопка-подсказка «Ұпайлар» в шапке | присутствует | присутствует (`button "Ұпайлар"` в a11y-дереве) | a11y-снапшот после входа |
| 4a | `#/leagues/join/ABCD2345`, гость | экран и гейт | «Кодпен кіру» + «Аккаунт қажет», не стартовый экран | подтверждено | screens/stage-8-verify-03-guest-join-gate.jpeg |
| 4b | Таб при гейте | подсветка таба | «Лигалар» selected | подтверждено (`tab "Лигалар" selected` в a11y-дереве) | там же |
| 4c | Открытие входа поверх гейта | адрес не меняется | `#/leagues/join/ABCD2345` | адрес не изменился (проверено `location.hash` до/после клика «Кіру») | screens/stage-8-verify-04-login-over-join.jpeg |
| 5 | Возврат после входа | экран и предзаполнение | «Кодпен кіру», поле «Шақыру коды» = `ABCD2345` | подтверждено | screens/stage-8-verify-05-after-login-join-prefill.jpeg |
| 6a | Мини-лига, кнопки | подписи двух кнопок | «Кодты көшіру» / «Шақыруды көшіру» | подтверждено (labels совпадают дословно) | screens/stage-8-verify-06-leagues-list.jpeg |
| 6b | Клик «Шақыруды көшіру» | снек | «Шақыру көшірілді» | появился снек с этим текстом | screens/stage-8-verify-07-copy-invite-snack.jpeg |
| 7 | Консоль | ошибки Flutter/hydration за весь прогон (guest/login/OTP/join/leagues) | чисто | 0 error/warn на всех этапах, включая `includePreservedMessages` | — |

## Методологическая заметка (не находка)
При явном переходе на `.../?cachebust=...#/` (пустой путь `/` руками через `navigate_page`) видел `GoException: no routes for location: /` — это ровно грабля #2 из инструкции, но source другой: причина не в кеше `main.dart.js`, а в том, что этот сценарий (руками задать hash `#/`) не соответствует реальной навигации — бренд-новая вкладка на bare URL (без hash вообще) и обычный клик по вкладкам всегда резолвятся корректно (`#/matches` / `#/fantasy`, воспроизведено дважды). Проверено отдельно и не записано как баг согласно инструкции задания.

## Работает
guest→`#/matches` · logged-in→`#/fantasy` · гейт «Аккаунт қажет» на `#/fantasy` и на `#/leagues/join/:code` для гостя · таб-подсветка «Лигалар» при join-гейте · вход через `+77010000002`+OTP из лога `console`-провайдера · возврат на «Кодпен кіру» с предзаполненным кодом `ABCD2345` · копирование инвайта мини-лиги со снеком · консоль чистая на всём прогоне.

## Не удалось проверить (слепые зоны)
- Диплинк `qfl://...` извне приложения (открытие из другого приложения/системы) — вне скоупа web-сборки, нужен прогон на устройстве.
- Universal Links / App Links регистрация в манифестах (AndroidManifest/Info.plist) — не относится к рантайм-проверке web.
- Фактическое содержимое системного буфера обмена после «Кодты көшіру» / «Шақыруды көшіру» (headless Chrome-профиль MCP не даёт читать clipboard) — проверено только появление снека, не сам скопированный текст.
- Кнопка «Кодты көшіру» (первая, копирование кода лиги без ссылки) кликом не нажималась — по чек-листу это не требовалось, наличие и подпись кнопки подтверждены снапшотом.
- Известный незначащий шум `DartError: Invalid modifier location: +` при посимвольном вводе телефона не воспроизводился и не проверялся намеренно — ввод телефона делался через `fill` (по инструкции), а не посимвольно.
- Планшетная ширина 834×1112 не снималась (помечена «по желанию» в задании).

## Скриншоты
- /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-01-guest-root-matches.jpeg
- /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-02-guest-fantasy-header.jpeg
- /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-03-guest-join-gate.jpeg
- /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-04-login-over-join.jpeg
- /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-05-after-login-join-prefill.jpeg
- /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-06-leagues-list.jpeg
- /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-07-copy-invite-snack.jpeg
- (debug, не по делу) /Users/mukhametkazineldar/Projects/my-projects/QPL/.claude/tasks/QFL-W6/checks/screens/stage-8-verify-debug-root-nohash.jpeg — иллюстрация методологической заметки выше, не находка.
