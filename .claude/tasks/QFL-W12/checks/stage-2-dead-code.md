# Dead code — QFL-W12, этап 2 «Битва клубов — расчёт и контракт» (backend)

База сравнения: рабочее дерево vs `1f15b1f` (`git diff 1f15b1f` + `git status --short`,
untracked включены).

## Результат

Ничего осиротевшего не найдено. 0 удалить, 0 под вопросом.

## Что проверялось

1. **Переименование `_average` → `average_points` (`rounds.py`)**
   - `grep -rn "_average\b" backend --include="*.py"` — 0 совпадений на старое имя
     (только несвязанные `form_average` в `price_list.py`/тестах — другой символ).
   - `grep -rn "average_points" backend --include="*.py"` — используется из `rounds.py`
     (внутренний вызов в `summary_of`) и из `battle.py` (`_side`, импорт на строке 44) — два
     разных места, повышение видимости с приватной до публичной оправдано.

2. **`backend/apps/fantasy/battle.py` (новый модуль) — импорты, константы, поля dataclass'ов,
   ветки**
   - Импорты: `models` (Outcome(TextChoices)), `Count`/`F`/`Sum` (все три — в
     `_club_averages`), `Team`, `FantasyRound`, `FantasyRoundFan`, `FantasyRoundMatch`,
     `FantasyRoundScore`, `FantasySeries`, `FantasyTeam`, `Match`, `average_points` —
     проверено построчным grep по файлу, у каждого импорта есть использование ниже.
   - Константы `POINTS_FOR_WIN`/`POINTS_FOR_DRAW` — оба используются в `_record`.
   - Поля dataclass'ов `ClubSide` (`club`, `average`, `fans`), `ClubMeeting` (`match`, `home`,
     `away`, `outcome` + свойство `played`), `RoundBattle` (`fantasy_round`, `my_club`,
     `threshold`, `meetings`), `BattleRow` (`club`, `played`, `won`, `drawn`, `lost`, `points`,
     `average_total`, `place`), `_Tally` (те же поля минус `place`) — сверены с
     `ClubSideSerializer`/`ClubMeetingSerializer`/`RoundClubBattleSerializer`/
     `ClubBattleRowSerializer` в `serializers.py`: каждое поле отдаётся клиенту или читается в
     `_record`/`_placed`.
   - Ветки `_outcome` (`UPCOMING`/`SKIPPED`/`DRAW`/`HOME`/`AWAY`) — все пять покрыты
     отдельными тестами в `test_fantasy_club_battle.py` (проверено по именам тестов), значит
     достижимы и не задвоены.
   - Функции, которые упоминает промпт как места былой правки параметра `_record` и выборки
     туров в `standings` (`series.rounds_of`, `series.with_fixtures`, `leagues.series_clubs`
     — упомянуты в докстринге `standings` как альтернативы, от которых сознательно
     отказались): `grep -rn "rounds_of\b|with_fixtures|series_clubs" backend --include="*.py"`
     — все три по-прежнему вызываются из других мест (`serializers.py:193`, `series.py:82`,
     `leagues.py:476`, `seed_fantasy_rivals.py:314`) — это не сироты, `battle.py` просто их
     не использует по архитектурной причине, объяснённой в докстринге.

3. **Удалённый тест `test_the_battle_is_closed_to_anonymous_clients`**
   (файл `test_fantasy_club_battle.py` untracked, целиком новый — «удаление» произошло до
   первого коммита этапа, сравнивать не с чем построчно, поэтому проверялась осиротелость
   инфраструктуры файла на его финальном состоянии)
   - Импорты `AccessToken`, `get_user_model`, `timedelta`, `Any`, `Client` — у каждого ≥1
     использование в оставшихся 19 тестах (проверено grep по каждому символу).
   - Хелперы/фикстуры `pair()` (27 вхождений), `fan()` (58), `clubs` (39), `outcomes()` (2),
     `battle_url()` (3), `played_round` (97), `active_series` (103) — все используются
     многократно за пределами удалённого теста.
   - Дублирующий контрактный тест на анонимный доступ существует в проекте как паттерн
     (`test_api_auth_contract.py::test_authenticated_path_answers_anonymous_with_401`,
     параметризованный по путям) — подтверждает, что удаление не оставило непокрытый кейс.

4. **`models.py`/`serializers.py`/`urls.py`/`views.py`/миграция** — все правки только
   аддитивные (новое поле `min_fans_per_club` + constraint, новые сериализаторы, новые
   `path()`, новые view-классы); диф `git diff 1f15b1f --stat` подтверждает только вставки в
   этих файлах (0 удалений). Осиротеть тут нечему.

## Осознанно оставлено

- `rounds_of`, `with_fixtures`, `series_clubs` — выглядят как кандидаты, которые `battle.py`
  мог бы переиспользовать, но он их сознательно обходит стороной (объяснено в докстрингах
  `standings`/`_fixtures`); они живые для остальных вызывающих мест, трогать нельзя.
- `average_points` — публичный (без `_`) при одном внешнем вызывающем модуле (`battle.py`)
  плюс внутреннем (`rounds.py`); это ровно тот случай из ТЗ проверки, где повышение видимости
  оправдано использованием больше чем из одного места.

## Под вопросом

Нет пунктов под вопросом — по всем находкам подтверждение получено за разумное время.

`docs/openapi.yaml` и `mobile/lib/api/**` не аудировались (сгенерированы, вне области по
инструкции).
