# QFL-W9 — pro-review этапа 7 «Демо №1 в КФФ — стенд, прогон, отчёт»

База сравнения: `git diff 2410d37` (коммит предыдущего этапа) + рабочее дерево + untracked
(`mobile/integration_test/support/team_flow.dart`, `mobile/test/features/fantasy/my_team_request_test.dart`,
`.claude/tasks/QFL-W9/TEST-PLAN.md`, `.claude/tasks/QFL-W9/checks/stage-7-demo-report.md`).

## Находки

🟠 **Major** `mobile/lib/features/fantasy/my_team_providers.dart:69-79` — `setEmblem` молча
глотает случай «команды сейчас нет в состоянии» и обманывает пользователя сообщением «сохранено».
Проблема: `final current = state.value; if (current == null) return;` — если `myTeamProvider`
в этот момент `AsyncError` (например, фоновый pull-to-refresh (`onRefresh` в `fantasy_screen.dart`
→ `MyTeamController.refresh()` → `state = await AsyncValue.guard(fetchMyTeam)` без
`copyWithPrevious`, то есть `state.value` становится `null` при отказе), метод тихо возвращается,
ничего не отправив на сервер и не бросив исключение. Вызывающий код (`team_emblem_sheet.dart:_save`)
не видит исключения → показывает `SnackBar(l10n.fantasyEmblemSaved)` и закрывает лист, хотя
эмблема не изменилась. Это прямо противоречит собственному комментарию метода тремя строками выше
(«Отказ не глотает») и тому самому классу дефектов, который этот же этап только что чинил на этой
же кнопке («живой прогон нашёл: смена эмблемы не работала — приложение молчало о реальном
результате запроса»). Сценарий: пользователь тянет список вниз (обновление), сеть на миг рвётся,
он успевает открыть лист эмблемы и нажать «Сохранить» до того, как обновление осядет ошибкой —
получает лживое «Эмблема сохранена» и закрытый лист.
Фикс: не глотать это состояние тихо — либо не давать открыть/использовать лист без гарантированно
свежего `current` (перечитать команду перед записью), либо дать `setEmblem` бросать понятное
исключение (например, свой `StateError`/доменную ошибку), которое `_save` ловит наравне с
`ApiException` и показывает как отказ, а не как успех.

🟡 **Minor** `mobile/test/features/fantasy/team_emblem_test.dart:59,72` — добавлено поле
`writtenNames` (собирает имена, ушедшие вместе с эмблемой), но оно нигде не проверяется ни одним
`expect` в файле — мёртвая инструментация теста. Раз уж фейковый репозиторий уже умеет её
записывать, тест «выбранная пара уходит одним запросом» (строка ~248) — то самое место, где
стоило добавить `expect(repository.writtenNames, ['Менің командам'])`, иначе поле выглядит как
недоделанная правка после ревью самого автора.
Фикс: добавить проверку или убрать поле, если оно избыточно на фоне отдельного
`my_team_request_test.dart`, который уже покрывает реальную сериализацию имени.

⚪ **Nit** `mobile/lib/core/widgets/club_logo.dart:86-94` vs `mobile/lib/core/widgets/player_avatar.dart:82-85` —
идентичный `frameBuilder` (`wasSynchronouslyLoaded || frame != null ? child : placeholder`)
скопирован дословно во второй раз (после уже задублированного `loadingBuilder`). Кандидат на общий
хелпер вроде `imageFrameBuilder(placeholder)` в `core/widgets/`, раз паттерн повторяется третий раз
подряд в двух местах.
Фикс: не блокирует, но стоит вынести при следующей правке этих виджетов.

⚪ **Nit** `.claude/tasks/QFL-W9/STAGES.md` (решение kickoff 4) называет функцию
`_with_stand_logos` (мн. число), в коде она `_with_stand_logo` (`backend/apps/providers/mock.py:145`).
Опечатка в документации, не в коде.

## Что перепроверено адверсариально и НЕ вошло в отчёт

- **Внимание 1 (`MyTeamRepository.setEmblem`, read-modify-write).** Предусловие описано честно:
  подтверждено, что экрана переименования команды в приложении нет (`grep` по
  `mobile/lib/features/fantasy` не находит ни одного пути записи имени, кроме создания), и что
  `PatchedTeamProfile.toJson` (`.g.dart`) действительно всегда пишет ключ `name` (freezed +
  `json_serializable` без `includeIfNull: false`), то есть 400 без имени — реальный, а не
  придуманный риск. Альтернативы в рамках сгенерированного клиента нет: тело `@Body()` типизировано
  (`retrofit`), а глобальный `include_if_null: false` в `swagger_parser.yaml` сломал бы семантику
  `favorite_team: null` у `PatchedMe` — сама эта развилка честно названа в коде и в STAGES.md.
  Приём идентичен уже принятому `ProfileRepository.setFavoriteClub` — не дубль, а сознательное
  повторение согласованного паттерна с указанием на первоисточник. Претензий нет, кроме отдельного
  найденного дефекта выше (guard `current == null`).
- **Внимание 2 (`_with_stand_photos` vs `_with_stand_logo` в `backend/apps/providers/mock.py`).**
  Расхождения нет: обе функции используют общий `_stand_media_base()`, добавленный этим же дифом,
  что фактически убрало дублирование (раньше сборка базового URL была только внутри
  `_with_stand_photos`). Тесты `test_team_gets_logo_from_stand` и
  `test_team_list_gets_the_same_logo_as_a_single_team` целенаправленно проверяют, что `get_team` и
  `get_teams` не расходятся между собой — ровно тот риск, который стоило проверить.
- Проверено, что `_color_for` никогда не даёт (0,0,0) (диапазон 128–255 на канал), поэтому вставка
  в `_logo_png` не может слиться с фоном и стать неотличимой от сплошной заливки — тест
  `test_logo_is_not_a_flat_fill` не поймал бы регрессию только случайно.
- Проверено, что `TokenRefreshView.post` перехватывает именно `User.DoesNotExist` (импорт есть),
  `InvalidToken` от `rest_framework_simplejwt.exceptions` — `AuthenticationFailed` c
  `status_code=401` и `default_code="token_not_valid"`, что совпадает с ассертом нового теста.
  Побочный `Package.resolved` (лок `sentry-cocoa`) — безобидный артефакт первой iOS-сборки ветки,
  честно объяснён в журнале STAGES.md.
- Дедуп с этапами 1–6: новых копий `stand_media`/`seed_mock_media`/`emblem`/`kits` не найдено — этап
  только достраивает существующие модули по объявленному правилу «второе правило имён», без
  параллельных реализаций.

## Вердикт

**Approve with comments.** Бэкенд-часть (стенд-медиа, рефакторинг общего `_stand_media_base`,
фикс 500→401) сделана чисто и хорошо протестирована, включая ровно тот риск расхождения
`get_team`/`get_teams`, который просили проверить. На мобильной стороне решение read-modify-write
для `setEmblem` — обоснованный и честно задокументированный компромисс в рамках ограничений
сгенерированного клиента, без дублирования нового кода. Единственная находка уровня блокера
для мержа — 🟠 Major на `my_team_providers.dart`: неудачный edge-case той самой ошибки, которую
этап только что чинил (ложное «сохранено» вместо видимого отказа), стоит закрыть до PR или
явно перенести в журнал этапа как принятый риск.

Проверено: полный текст всех изменённых/новых файлов диффа этапа 7 (backend: `accounts/views.py`,
`providers/mock.py`, `providers/stand_media.py`, `providers/management/commands/seed_mock_media.py`
и их тесты; mobile: `my_team_repository.dart`, `my_team_providers.dart`, `club_logo.dart`,
`player_avatar.dart`, соответствующие тесты, `integration_test/support/{picker_flow,team_flow}.dart`,
`player_picker_flow_test.dart`, `my_team_request_test.dart`); STAGES.md, TEST-PLAN.md,
stage-7-demo-report.md на согласованность с кодом; смежные файлы вне диффа, задействованные как
эталон (`profile_repository.dart`, `team_emblem_sheet.dart`, `fantasy_screen.dart`,
`patched_team_profile.*`, `catalog/serializers.py`). Повторный прогон lint/mypy/pytest/flutter не
делался — использованы указанные в промпте зафиксированные числа.
