# pro-review — QFL-W6, этап 4b «Правка состава»

База: `ca85677` (этап 4a) + неотслеживаемые новые файлы.
Рубрики: A) `CLAUDE.md` + `.claude/pipeline.config.md` (проектного `.claude/skills/pro-review/` в репо нет), B) senior best-practices.
Прочитано целиком: 12 файлов дифа (mobile/lib × 9, mobile/test × 2, backend/tests × 1) + смежное окружение (`my_team_providers.dart`, `api_providers.dart`, `session_providers.dart`, `account_guard.dart`, `api_exception.dart`, `apps/fantasy/lineup.py`).

Сводка: 🔴 0 · 🟠 2 · 🟡 4 · ⚪ 3.

---

## 🟠 Major

### 1. `mobile/lib/features/fantasy/fantasy_screen.dart:92,110,163,233,238` — плашка «Өзгерістер сақталмады» залипает

**Проблема.** `_saveFailed` сбрасывается только в двух местах: успешное сохранение (`:233`) и смена тура (`:110`). Ни возврат правки руками, ни выброс черновика через диалог ухода его не гасят. Сценарий:

1. правка → «Сақтау» → сервер отказывает не-`round_locked` кодом (`budget_exceeded`, `ApiUnavailable`) → `_saveFailed = true`, плашка «Изменения не сохранены» на поле;
2. пользователь возвращает перестановку обратно двумя тапами → `draft.isDirty == false`, кнопка сохранения исчезает, `unsavedChangesProvider` = false;
3. плашка «Изменения не сохранены» продолжает висеть, хотя несохранённого ничего нет.

Второй, более грубый вход в то же состояние: после отказа уйти в «Матчтар» → «Шығу» (черновик выброшен, `myTeamProvider` не менялся, `_TeamState` жив в `IndexedStack`) → вернуться в «Фэнтези». Плашка на месте, состав серверный.

**Фикс.** Не держать это флагом состояния экрана, а выводить: `hasUnsavedChanges: _saveFailed && (draft?.isDirty ?? false)` в `build` (`:163`). Тест `«закрытый тур: подпись, режим чтения и правки на виду»` при этом остаётся зелёным — там черновик как раз dirty.

### 2. `mobile/lib/features/fantasy/squad_draft_providers.dart:19-32` — черновик не привязан ни к сессии, ни к команде

**Проблема.** `squadDraftProvider` и `unsavedChangesProvider` — `NotifierProvider` без `autoDispose`, поле `_draft` переживает всё. `build()` возвращает `edited`, как только `edited.isDirty`, ни на кого не оглядываясь. Идентичности пользователя в этом решении нет.

Реальный вход — истечение сессии, а не выход из аккаунта (выход прикрыт диалогом смены таба): `AuthInterceptor` не смог обновить токен → `onSessionExpired` → `SessionController.expire()` (`session_providers.dart:56`) → `state = false`, и всё. `myTeamProvider` не инвалидируется (`api_providers.dart:18-20` читает токены через `ref.read`), `_draft` не трогается, `unsavedChanges` остаётся `true`. `AccountGuard` подменяет содержимое таба приглашением войти; после входа **другим номером** `_MyTeam` читает всё тот же живой `AsyncData` с командой предыдущего пользователя, а `squadDraftProvider.build()` отдаёт его же грязный черновик — с кнопкой «Сақтау».

Радиус — запись, а не только показ: `set_squad` (`backend/apps/fantasy/lineup.py:337-392`) принимает любые пятнадцать игроков серии, проходящих по линиям, бюджету и лимиту клубов, и считает разницу с прошлым составом трансферами. Проверки «это твои нынешние игроки» там нет и быть не может — это и есть механизм трансферов. То есть `PUT` перепишет состав нового пользователя чужим и спишет с него стоимость трансферов.

Корень (`myTeamProvider` не сбрасывается на смене сессии) старше 4b — он приехал с этапом 4a. Но до 4b это была устаревшая картинка, а 4b добавил к ней `PUT`.

**Фикс** в границах этого этапа: запомнить, чьё это, и ронять черновик, когда «чьё» изменилось.

```dart
int? _teamId;

@override
SquadDraft? build() {
  final team = ref.watch(myTeamProvider).value;
  if (team?.id != _teamId) {           // другая команда — чужой черновик не наследуется
    _teamId = team?.id;
    _draft = null;
    ref.read(unsavedChangesProvider.notifier).set(unsaved: false);
  }
  final edited = _draft;
  if (edited != null && edited.isDirty) return edited;
  return _draft = team?.round == null ? null : SquadDraft.of(team?.squad);
}
```

Полное лечение (инвалидировать `myTeamProvider` и `squadDraftProvider` при смене `sessionProvider`) стоит завести отдельной строкой в STAGES.md — оно шире 4b.

---

## 🟡 Minor

### 3. `mobile/lib/features/fantasy/fantasy_screen.dart:190-202` — `_onTap` берёт `_selectedId` сырым, мимо собственного guard'а

`_selectedOf` (`:180-187`) специально умеет вернуть `null` для игрока, который «уже уехал из состава», — и панель действий на этом корректно исчезает. `_onTap` тот же `_selectedId` читает напрямую:

```dart
final selected = _selectedId;
if (selected == null || !draft.canSwap(selected, playerId)) { ... }
_swap(selected, playerId);
```

`canSwap(stale, starter)` → `!(isStarter(stale) && isStarter(starter))` → `!(false && true)` → `true`, дальше `SquadDraft.swap` уходит в ветку старт↔скамейка и падает на `bench.firstWhere((row) => _idOf(row) == substitute)` (`squad_draft.dart:196`) — `StateError: No element`. Исключение в обработчике жеста Flutter проглотит в консоль, тап просто ничего не сделает.

Вход: выделить игрока, потянуть вниз обновление, получить состав того же тура без него (второе устройство; с этапа 5 — экран трансферов). Тур тот же, значит `didUpdateWidget` (`:107`) `_selectedId` не обнулит.

**Фикс** — одна строка: `final selected = _selectedOf(draft)?.player.id;`. Заодно стоит дать `SquadDraft.swap` `orElse`-ветку или ранний `return (draft: this, refusal: null)`, если id вообще нет в составе.

### 4. `mobile/lib/features/fantasy/squad_draft_providers.dart:77-84` — сохранение прошло, перечитывание упало: экран показывает отказ загрузки и молчит про успех

`save()` после успешного `PUT` зовёт `myTeamProvider.notifier.refresh()`, а тот кладёт результат через `AsyncValue.guard` (`my_team_providers.dart:29`). Сорвалась сеть между двумя запросами — `myTeamProvider` уходит в `AsyncError`, `_MyTeam` (`fantasy_screen.dart:53`) подменяет весь экран на `LoadFailureView`, `_TeamState` размонтируется, и `if (!mounted) return;` (`:232`) съедает «Құрам сақталды». Пользователь видит «не удалось загрузить» ровно после того, как состав записался, и логично жмёт «Сақтау» ещё раз (`PUT` идемпотентен — новый бэкенд-тест это как раз закрывает, — но человеку об этом никто не сказал).

**Фикс.** Показать подтверждение до перечитывания, либо не ронять экран: `refresh()` в этой ветке заворачивать и оставлять прежний `AsyncData` (плашка «данные могли устареть»), а не `AsyncError`.

### 5. Дубль правила «порядок скамейки» и парных хелперов внутри дифа этапа

- `squad_layout.dart:56-63` и `squad_draft.dart:75-82` — посимвольно тот же компаратор `(a.benchOrder ?? benchSize).compareTo(b.benchOrder ?? benchSize)` с тем же намерением в комментарии. Это правило серии (§4.1, очередь автозамен), а не деталь двух конструкторов: разъедутся — режим чтения и режим правки покажут разную скамейку.
- `squad_layout.dart:106-111` `_armband` и `squad_draft.dart:321-326` `_idWhere` — один и тот же «id первой строки, удовлетворяющей предикату», в двух приватных копиях.

**Фикс.** В `squad_layout.dart` (там уже живут `squadSize`/`benchSize`/`squadScheme`) поднять `List<SquadPlayer> benchInOrder(Iterable<SquadPlayer> rows)` и `int? playerIdWhere(Iterable<SquadPlayer>, bool Function(SquadPlayer))`, звать из обоих `of`.

### 6. `mobile/lib/features/fantasy/widgets/team_header.dart:79` — `48` второй копией рядом с темой

`minimumSize: const Size(0, 48)` повторяет число из `app_theme.dart:96` (`Size.fromHeight(48)`), и комментарий выше это честно называет. CLAUDE.md: размеры — через `ThemeData`/`core/theme/`. Меняется высота кнопок в теме — здесь остаётся старая.

**Фикс.** Константа в `core/theme/` (`AppSizes.buttonHeight`), обе точки читают её.

---

## ⚪ Nit

7. `fantasy_screen.dart:121,136` — `draft != null && isEditable` и `selected != null && draft != null`: `isEditable` уже включает `draft != null` (`:119`). Второе условие нужно только промоушену типа — читается как забытая проверка. Понятнее `if (selected != null && isEditable)` с промоушеном через локальную переменную.

8. `squad_field.dart:71` — параметр `hasUnsavedChanges` называет не то, что означает: экран передаёт в него `_saveFailed`. Имя вроде `saveFailedNotice` сняло бы половину пункта 1 ещё на чтении сигнатуры.

9. `squad_layout.dart:57-59` — комментарий утверждает, что `benchOrder` пуст у вратаря скамейки. Это неверно: `CheckConstraint fantasysquad_bench_order_for_bench_only` (`apps/fantasy/models.py:376-378`) запрещает `NULL` у любой строки скамейки, а `set_squad` (`lineup.py:409`) нумерует всех подряд `enumerate(bench, start=1)`, вратаря включительно. В общую очередь вратарь действительно не встаёт, но не через пустой `benchOrder`, а через проверку схемы в `_apply_substitutions` (`lineup.py:170-200`). Комментарий старше 4b, но этап скопировал по нему сортировку в `squad_draft.dart` — почистить обе.

---

## Что сделано хорошо

- Правила игры вынесены из виджетов в `SquadDraft` и проверяются таблицей значений (`squad_draft_test.dart`, 18 unit-тестов на схему, повязки и тело запроса) — §11 соблюдён буквально, а не формально.
- Инвариант повязок собран в одном `_with`, а не размазан по трём мутаторам; «капитан ушёл на скамейку → повязка вице, вице пустеет» покрыт тестом.
- Два пути к перестановке (drag + два тапа) — не украшение: второй путь и есть то, что вообще можно проверить widget-тестом и озвучить скринридером, и в коде это названо явно.
- ARB полон во всех трёх локалях, все 15 новых ключей используются, ни одной строки в коде; казахский несёт `description` у каждого ключа.
- Бэкенд-тест на идемпотентность `PUT` закрывает ровно тот сценарий, который клиент прикрывает гашением кнопки, — и не полагается на клиента (§11).

## Главный риск

Пункт 2: черновик состава — единственное в приложении состояние, которое переживает смену пользователя и при этом умеет писать на сервер. Пункт 1 — самая заметная из мелочей: ложное «не сохранено» на ключевом экране продукта подрывает ровно ту метрику доверия, ради которой писался §11.

## Вердикт

**Request changes** — до мержа закрыть 🟠 1 и 🟠 2 (обе правки локальные, суммарно ~15 строк), 🟡 3 (одна строка) стоит взять туда же. 🟡 5 и 🟡 6 можно отложить до этапа 5, где `squad_layout.dart` всё равно будет открыт.
