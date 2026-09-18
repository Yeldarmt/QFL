# Dead-code — QFL-W9, этап 6 «Эмблема команды пользователя»

База сравнения: `git diff 1d2ff34` + untracked-файлы этапа.

## Результат

Ничего осиротевшего не найдено: 0 удалить, 0 под вопросом.

## Что смотрел

1. **`mobile/lib/api/models/patched_team_name.dart` (удалён вручную вслед за `make gen-api`).**
   Grep по всему репозиторию (`*.dart`, `*.py`, `*.yaml`) на `PatchedTeamName`/`patched_team_name` — 0 ссылок в коде. Единственные совпадения — историческая документация задач (`.claude/tasks/QFL-W6/FEATURE-MAP.md`, `.claude/tasks/QFL-W6/checks/stage-7-pro-review.md`, `.claude/tasks/QFL-W9/STAGES.md`), это архив хода предыдущих этапов, не код — вне области чекера. Импорт и экспорт переключены на `PatchedTeamProfile` в `v1_client.dart` и `export.dart` (проверено диффом). Сгенерированные `.freezed.dart`/`.g.dart` для удалённого файла на диске не остались — по конвенции проекта они не коммитятся и не пишутся вручную.

2. **`mobile/lib/api/models/team_name.dart` (сосед `patched_team_name.dart`, не тронут этим этапом).**
   Не сирота: используется в `my_team_repository.dart` (`createTeam`) и `v1_client.dart` (`v1FantasyMyTeamCreate`) — создание команды осталось на нём по решению kickoff этапа 6 недели 9.

3. **8 констант палитры эмблемы в `app_colors.dart` (`emblemGold` … `emblemSteel`).**
   Все восемь читаются одним местом — `switch` в `emblem_palette.dart` (`emblemColorOf`), которое, в свою очередь, вызывается из `team_emblem.dart` и `team_emblem_sheet.dart`. Подтверждено grep + чтением файла.

4. **Токен `AppSizes.teamEmblem` в `app_spacing.dart`.**
   Используется как дефолт размера в `TeamEmblem` (`core/widgets/team_emblem.dart`) — подтверждено чтением файла.

5. **23 новых ключа ARB (`fantasyEmblem*`, `emblemSymbol*`, `emblemColor*`).**
   Прогнан grep по каждому из 23 ключей отдельно по `mobile/lib/**/*.dart` (исключая генератор `app_l10n`) — у каждого ровно один call-site: `fantasyEmblem*` — в `team_emblem_sheet.dart`/`team_header.dart`, `emblemSymbol*`/`emblemColor*` — в `extension EmblemSymbolLabel`/`EmblemColorLabel` (`core/l10n/enum_labels.dart`), которые сами вызываются из `team_emblem_sheet.dart` (`option.label(l10n)`). Ключи присутствуют во всех трёх ARB (`en`/`kk`/`ru`) — проверено диффом каждого файла.

6. **Бэкенд: `TeamNameSerializer` и `TeamProfileSerializer`.**
   Оба живые: `TeamNameSerializer` остался на `create` в `views.py` (`MyTeamView.post` — не менялся этим этапом, диффом подтверждено, что метод патча единственное, что переключилось), `TeamProfileSerializer` — новый, используется в `MyTeamView.patch`. Оба импортируются в `views.py`, оба есть в `extend_schema`.

7. **`emblem_symbol`/`emblem_color` в `TeamRefSerializer`, `MyTeamSerializer`.**
   Поля добавлены полям сериализаторов и сразу используются в `MyTeamSerializer` (`source="team.emblem_symbol"` и т.д.) и `TeamRefSerializer` — не сироты, это часть контракта этапа. Dart-модели `TeamRef`/`MyTeam` перегенерированы синхронно (поля обязательные, `required`) — проверено `git diff` по обеим сторонам.

8. **`showTeamEmblemSheet` / `TeamHeader.onEmblem` / `MyTeamController.setEmblem` / `MyTeamRepository.setEmblem`.**
   Вся цепочка вызовов новых символов прослежена до конца: `fantasy_screen.dart` → `team_header.dart` (`onEmblem`) → `team_emblem_sheet.dart` (`showTeamEmblemSheet`) → `my_team_providers.dart` (`setEmblem`) → `my_team_repository.dart` (`setEmblem`) → `v1_client.dart` (`v1FantasyMyTeamPartialUpdate`). Каждое звено подтверждено чтением файла и grep на имя символа.

9. **`ShareCard`/`RoundShareCard`/`SquadShareCard` — новые обязательные параметры `emblemSymbol`/`emblemColor`.**
   Все call site'ы (`round_share_button.dart`, `squad_share_button.dart`, и тесты `share_cards_test.dart`) обновлены под новую сигнатуру — диффом подтверждено, что нет места, откуда виджет вызывается со старой сигнатурой (иначе `flutter analyze` упал бы на обязательный именованный параметр).

10. **Недостижимый код в изменённых функциях.** Прошёл по `FantasyTeam.save()` (новая ветка `if self._state.adding and not self.emblem_symbol`), `MyTeamView.patch` (переключение сериализатора) — веток, которые проверка `return`/`raise` могла бы оставить мёртвыми, не найдено: обе функции сохранили единственный путь выполнения, добавление находится перед `super().save()`/`payload.save()`, а не после.

11. **Ассеты.** Этап не добавляет картинок/шрифтов — эмблема рисуется глифами Material Icons (`iconOfEmblemSymbol`) поверх цветной заливки, ассетов нет и, соответственно, сирот-ассетов быть не может.

## Под вопросом

Нет пунктов.

## Осознанно оставлено

- **`TeamNameSerializer` (backend) и `TeamName`/`PatchedTeamName`-аналог на Dart (`team_name.dart`)** — не заменены `TeamProfileSerializer`/`PatchedTeamProfile` по решению kickoff этапа 6 недели 9: создание команды остаётся отдельным узким контрактом на одно поле «имя», правка имени+эмблемы — отдельным на два поля. Оба используются, оба нужны.
- **Упоминания `PatchedTeamName` в `.claude/tasks/QFL-W6/FEATURE-MAP.md` и `.claude/tasks/QFL-W6/checks/stage-7-pro-review.md`** — исторические записи прошлых этапов (архив хода работы), не код приложения и не часть дифа этого этапа; чистка архивных `.md` вне области dead-code-чекера.
