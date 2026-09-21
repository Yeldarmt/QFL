# Dead code — QFL-W9, этап 7 (демо №1 в КФФ)

База сравнения: `2410d37` → рабочее дерево (этап не закоммичен), включая неотслеживаемые
`mobile/integration_test/support/team_flow.dart` и `mobile/test/features/fantasy/my_team_request_test.dart`.

## Итог

**0 удалить / 1 под вопросом.**

| # | Что | Где | Почему осиротело | Как проверено | Уверенность |
|---|-----|-----|------------------|---------------|-------------|
| 1 | Поле `writtenNames` в фейковом `_Repository.setEmblem` | `mobile/test/features/fantasy/team_emblem_test.dart:59,72` | Добавлено этим дифом вместе с параметром `name` у `setEmblem`, заполняется на каждый вызов (`writtenNames.add(name)`), но нигде в файле не читается — ни `expect`, ни другое использование. Не «осиротевший вызов», а не доведённый до конца хелпер: похоже, что assert на переданное имя предполагался, но не написан | `grep -rn "writtenNames" mobile/` — 2 совпадения, оба в этом файле (объявление и `.add`), ни одного чтения; проверка контракта имени уже покрыта отдельным `mobile/test/features/fantasy/my_team_request_test.dart` («правка эмблемы шлёт символ, цвет и имя команды»), так что поле похоже на дубль незаконченного намерения, а не на нужную заглушку | Средняя — не мёртвый код в строгом смысле «потерял call site», а неиспользуемый хелпер, добавленный самим этапом; включаю по прямому запросу проверить неиспользуемые хелперы в изменённых тестах |

## Проверено и чисто (переименования этапа)

- `SUBDIR` → `PLAYERS_SUBDIR`/`TEAMS_SUBDIR` (`backend/apps/providers/stand_media.py`): `grep -rn "\bSUBDIR\b" --include="*.py" .` — 0 совпадений старого имени во всём репо; оба новых имени используются в `seed_mock_media.py` и `test_stand_media.py`.
- `_tick` → `tick` (`mobile/integration_test/support/picker_flow.dart`): `grep -rn "_tick\b" --include="*.dart" .` — 0 совпадений в тестовой/интеграционной области (единственное совпадение `_tick` в репо — не связанный приватный метод `deadline_countdown.dart`, другой файл, не в скоупе); `tick` публичный используется и в `picker_flow.dart`, и в новом `team_flow.dart`.
- `_with_stand_photos` → выделен `_stand_media_base` (`backend/apps/providers/mock.py`): обе функции используются (`_with_stand_photos` на 99-й строке, `_stand_media_base` — в `_with_stand_photos` и в новой `_with_stand_logo`), старой большой функции с инлайновой сборкой `base`/`media` не осталось.
- `_encode`/`_png`/`_logo_png`/`_inset_color` (`seed_mock_media.py`): все четыре вызываются (`_png`→`_encode`, `_logo_png`→`_inset_color`+`_encode`), `_png` и `_logo_png` оба вызываются из `handle()`, `_encode` дублирования старой инлайновой сборки PNG-заголовка не оставил.
- `MyTeamRepository.setEmblem` (позиционные → именованные с `name`): `grep -rn "setEmblem(" --include="*.dart" .` — все вызовы и переопределения (`my_team_providers.dart`, `squad_draft_binding_test.dart`, `team_emblem_test.dart`, `my_team_request_test.dart`) обновлены на новую сигнатуру; старой позиционной формы `setEmblem(symbol, color)` в репозитории не осталось.
- `openTab`/`isAssembling`/`_scrollToSlot`/`_slotScrollLimit` (`picker_flow.dart`): все используются — `openTab` из `openFantasy` и напрямую из `player_picker_flow_test.dart` (переход на таб матчей), `isAssembling` в `assembleSquad`, `_scrollToSlot`/`_slotScrollLimit` внутри `openPicker`.
- Импорты в изменённых/новых тестах и в сценарии прогона (`team_flow.dart`, `my_team_request_test.dart`, `test_stand_media.py`, `test_accounts_auth_api.py`) — каждый импортированный символ имеет использование в теле файла; лишних `import` не найдено.
- `User` в `backend/apps/accounts/views.py` — импорт уже существовал до дифа (используется в новом `except User.DoesNotExist`), не новоиспечённый мёртвый импорт.

## Под вопросом

- П.1 (`writtenNames`) — не удалось найти документальное намерение автора (нет TODO/комментария рядом), решение — удалить поле или дописать `expect(writtenNames, ...)`, остаётся на усмотрение автора этапа.

## Осознанно оставлено

- `frameBuilder` в `ClubLogo`/`PlayerAvatar` — новый, не заменяет ничего: `loadingBuilder` продолжает работать, `frameBuilder` покрывает отдельное «файл скачан, кадр ещё не готов» состояние (описано в комментариях к обоим файлам) — оба билдера нужны одновременно, это не дублирование.
- `accounts/views.py` — `except User.DoesNotExist` перехватывает исключение модели, `User` не новый импорт (см. выше) — оставлено как есть, это не сирота.
- Комментарий/докстринг `MyTeamRepository.setEmblem` про предусловие «имя правит только этот путь» и ссылку на `profile_repository.dart:38` — не проверял отдельно (вне зоны дифа для dead-code), но не помечаю как находку: это документация решения, а не код.
