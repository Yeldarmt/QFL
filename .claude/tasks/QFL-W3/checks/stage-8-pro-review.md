# QFL-W3 — pro-review, коммит 75a0579 (внеэтапная правка внутри этапа 8)

Коммит: `75a0579` «лента туров открывается на текущем туре, а не на первом»
База сравнения: `266166d`
Файлы: `mobile/lib/features/matches/widgets/round_strip.dart`,
`mobile/test/features/matches/matches_screen_test.dart`, `.claude/tasks/QFL-W3/STAGES.md`

## Методология
Skill `.claude/skills/pro-review/SKILL.md` в репозитории отсутствует → рубрика A (CLAUDE.md
корня QPL) + рубрика B (senior best practices). Прочитан `pipeline.config.md` (mobile:
`flutter analyze`/`very_good_analysis`, тема/отступы только через `core/theme/`, ARB-only
строки). Файлы прочитаны целиком (не только хунк), включая точку использования
`RoundStrip` в `matches_screen.dart`.

## Адверсариальная перепроверка (выполнена руками, не со слов коммита)
- Собран старый `round_strip.dart` (из `266166d`) поверх нового теста и прогнан
  `flutter test --plain-name "лента прокручена к текущему туру"` — тест падает:
  `find.text('25 тур')` находит 0 виджетов (`Expected: exactly one matching candidate,
  Actual: Found 0 widgets`). Это подтверждает, что регресс-тест ловит именно заявленный
  баг, а не воображаемый. Файл возвращён к версии из коммита, `git status` чист.
- На текущей (исправленной) версии: `flutter test` — весь набор 175 тестов зелёный;
  `flutter analyze` (весь проект) — 0 замечаний.
- Проверены `didUpdateWidget` и жизненный цикл `_chipKeys`: логика прокрутки не менялась
  (тот же `GlobalKey` на номер тура, тот же `addPostFrameCallback` + `ensureVisible`),
  правка ограничена способом построения детей (`ListView.separated` → `Row` в
  `SingleChildScrollView`). Разделители между чипами (`if (index > 0) SizedBox(width:
  AppSpacing.sm)`) дают тот же зазор, что и прежний `separatorBuilder` — проверено построчно.
- Дедуп: `grep -rn "ensureVisible|ChoiceChip|GlobalKey" lib` вне `round_strip.dart` пусто —
  паттерн «прокрутка к выбранному чипу» в приложении единственный, дублирования нет.

## Находки

- 🟡 minor, `mobile/lib/features/matches/matches_screen.dart:80` + `round_strip.dart` —
  `RoundStrip` пересобирается на каждый тик `liveMatchesProvider` (раз в 30 c), потому что
  `_RoundsView.build` (строка 33) вычисляет новый `rounds:` (список) при каждом ребилде,
  включая ребилды из-за `ref.watch(liveMatchesProvider)` в той же функции (строка 75) —
  список пересоздаётся `[for (final round in rounds.value) round.round]` новым объектом,
  и Flutter гоняет `RoundStrip.build` заново. С ленивым `ListView.separated` это стоило
  ребилда ~5–8 видимых чипов, с `Row` — теперь всех 26 при каждом опросе. Фактически
  бесплатно (`ChoiceChip` — дешёвый виджет, просадки кадра не будет), поэтому не блокирует,
  но раз в задаче явно спрашивали про производительность — фиксирую как наблюдение.
  Фикс (не для этого этапа): читать live-оверлей не в `_RoundsView`, а ниже по дереву
  (`_MatchesList`, где он и используется), чтобы тик живого счёта не трогал `RoundStrip`.
- ⚪ nit, `mobile/lib/features/matches/widgets/round_strip.dart:39` — комментарий в
  докстринге хорошо объясняет решение (соответствует стилю остального кода — русские
  комментарии с обоснованием «почему», не «что»), содержательных претензий нет.

## Что проверено
Диф этапа целиком построчно (README-докстрока, `build`, `didUpdateWidget`,
`_scrollToSelectedAfterFrame`, тест); regression-тест адверсариально воспроизведён на
старой реализации (падает) и на новой (проходит); `flutter analyze` и `flutter test`
по всему проекту (0 замечаний / 175 passed); дедуп по паттерну «прокрутка к чипу» в
`lib/`; соответствие CLAUDE.md (`ThemeData`/`AppSpacing` вместо хардкода, отсутствие
новой зависимости — простое решение без пакетов вроде `scrollable_positioned_list`,
что соответствует правилу «не добавлять зависимость, если задача решается 20 строками»).
Не проверялось: реальный прогон на iOS/Android-симуляторе (это предмет самого этапа 8
целиком, а не этой точечной правки внутри него).

## Сводка
🔴 0 · 🟠 0 · 🟡 1 · ⚪ 1

## Вердикт
**Approve**
