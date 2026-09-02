# Dead code — QFL-W6, этап 8 «Диплинк приглашения и возврат стартового экрана на фэнтези»

База сравнения: `git diff 8cc58ce..HEAD` (пусто — этап не коммитился) + `git status`/`git diff` по рабочему дереву. Изменено: `mobile/lib/core/config/app_config.dart`, `mobile/lib/core/router/app_router.dart`, `mobile/lib/core/router/app_routes.dart`, `mobile/lib/features/fantasy/fantasy_screen.dart`, `mobile/lib/features/leagues/widgets/league_card.dart`, три ARB, `mobile/README.md`, `AndroidManifest.xml`, `Info.plist`, тесты; удалён `mobile/lib/core/widgets/coming_soon_view.dart`; добавлены `mobile/lib/core/deeplinks/deep_link.dart` + тест.

## Находки

Осиротевшего кода из-за этого этапа не найдено.

## Под вопросом

Нет пунктов.

## Осознанно оставлено / проверено и подтверждено живым

- **`ComingSoonView` удалён полностью.** `grep -rn "ComingSoonView\|coming_soon_view"` по всему `mobile/` (lib + test) — 0 совпадений. Последний вызывающий убрало ещё этап 7 (`leagues_screen.dart`), стартовая заглушка `/fantasy` снята этапом 4a — этап 8 закрывает последнюю ссылку (её и не было, файл уже был сиротой; удаление подтверждает стейдж-7 отчёт `stage-7-dead-code.md`, пункт «осознанно оставлено»).
- **Ключи `comingSoonTitle`/`comingSoonBody` удалены из всех трёх ARB** (kk/ru/en) синхронно. `grep -rn "comingSoon" --include=*.dart --include=*.arb .` — 0 совпадений в исходниках. Сгенерированные `lib/l10n/app_l10n*.dart` в git не коммитятся (`l10n.yaml`: `output-dir: lib/l10n`, комментарий явно говорит «сгенерированное в git не идёт»); прогнал `flutter test` по изменённым файлам — тестовый прогон сам гоняет `flutter gen-l10n` (`generate: true`), все 40 тестов из четырёх файлов прошли, значит регенерированные классы благополучно собрались без удалённых геттеров и без разночтений между локалями.
- **Новые ключи `leagueShareInvite`/`leagueInviteMessage`/`leagueInviteCopied`** — каждый использован: `l10n.leagueShareInvite` (tooltip второй кнопки, `league_card.dart:126`), `l10n.leagueInviteMessage(code, link)` (`league_card.dart:159`), `l10n.leagueInviteCopied` (`league_card.dart:161`). Подтверждено grep по `lib/` + покрыто тестом `leagues_test.dart` («вторая кнопка отдаёт приглашение целиком»).
- **`AppConfig.inviteLinkBase`** — используется в `league_card.dart:157` (сборка ссылки) и в `test/core/deeplinks/deep_link_test.dart:79` (тест на связку с роутом). Публичного API снаружи пакета не образует, но потребитель внутри `mobile/` есть — не сирота.
- **`deepLinkLocation` / `mobile/lib/core/deeplinks/deep_link.dart`** — подключён в `app_router.dart:44` (`redirect: (context, state) => deepLinkLocation(state.uri)`), плюс 10 юнит-тестов в `test/core/deeplinks/deep_link_test.dart`. Не сирота.
- **`sessionProvider` в `app_router.dart` и в скрытии кнопки очков `fantasy_screen.dart`** — оба места читают уже существующий провайдер (`lib/core/auth/session_providers.dart`, использовался ранее в `account_guard.dart`, `profile_providers.dart` и др.) — новый импорт, не новый символ, ничего не осиротело от его переиспользования.
- **Скрытие кнопки очков у гостя (`fantasy_screen.dart`) ничего не осиротило.** `AppRoutes.fantasyPoints`, `AppL10n.of(context).pointsTitle`, экран `FantasyPointsScreen` остаются достижимы для вошедшего — кнопка не удалена, а обёрнута в `if (ref.watch(sessionProvider))`. Проверено: `grep -rn "AppRoutes.fantasyPoints" lib` — используется только тут же, без изменений; тест `points_screen_test.dart` — новый кейс «вошедшему иконка очков в шапке есть» проходит и явно открывает экран через ту же кнопку.
- **`AppRoutes.leaguesJoin` (путь без кода) не стал дублем нового `join/:code`.** Используется двумя кнопками в `leagues_screen.dart` (`context.push(AppRoutes.leaguesJoin)`) — форма без кода из ссылки остаётся отдельным входом, оба пути ведут на один и тот же `JoinLeagueScreen`. Комментарий в `app_routes.dart` сам явно объясняет, почему у `join/:code` намеренно нет отдельной константы (её некому было бы читать — адрес приходит снаружи, собирается из `AppConfig.inviteLinkBase`) — что и подтверждено: `grep -rn "AppRoutes\." lib test | grep -i join` не находит обращений к несуществующей константе.
- **`AppRoutes.leaguePattern` / `leagueTeamPointsPattern`**, ранее найденные мёртвыми в `stage-7-dead-code.md`, в текущем коде уже отсутствуют (`grep` — 0 вхождений) — устранены до этого этапа, вне его дифа, упоминаю только чтобы не перепутать со свежей находкой.
- **`flutter analyze`** — «No issues found!» (very_good_analysis, включает `unused_import`/`unused_element`) — независимое подтверждение отсутствия неиспользуемых импортов/символов во всём затронутом дифе.
- **`flutter test` по четырём изменённым/новым тестовым файлам** (`deep_link_test.dart`, `app_router_test.dart`, `leagues_test.dart`, `points_screen_test.dart`) — 40/40 passed, включая ветки диплинка, гостя/вошедшего и повторной ссылки.

## Итог

**0 удалить / 0 под вопросом.**
