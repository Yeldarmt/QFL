# i18n-sweep — финальный прогон, QFL-W12 (вся ветка `a87ef53..HEAD`)

Механизм: mobile ARB `mobile/lib/l10n/arb/{app_kk,app_ru,app_en}.arb` (kk по умолчанию,
`flutter_localizations`/`intl` codegen — `app_l10n*.dart`) · backend — явные поля
`name_kk/name_ru/name_en` (`LocalizedNameModel`, `localized_name()` по `get_language()`),
НЕ modeltranslation.

Диф проверен: `git diff a87ef53 HEAD -- mobile backend` (все 10 коммитов недели, 121 файл).
Из них разобраны все места, где неделя добавляет копию пользователю: battle (этап 2–3),
фазы (этап 4), уровни (этап 5), Telegram-вход (этап 6), стенд/сценарий (этап 7, кода UI не
добавляет).

## Находки

Находок нет. Ниже — что и как проверялось (класс за классом), включая три целевых пункта
задания.

| # | Проверено | Класс | Результат |
|---|---|---|---|
| 1 | Хардкод в новых виджетах недели (`club_battle_screen.dart`, `club_battle_table.dart`, `club_meeting_card.dart`, `club_meeting_row.dart`, `phase_switch.dart`, `chip_strip.dart`, `result_badge.dart`, `score_text.dart`, `sign_in_screen.dart`, `telegram_auth.dart`, `profile_screen.dart`, `league_screen.dart`, `leagues_screen.dart`, `home_screen.dart`) — grep по `Text('...'`, `title: '...'`, литералам в пропсах | хардкод | не найдено; вся пользовательская копия идёт через `AppL10n.of(context).<key>` |
| 2 | `TelegramSignInFailed` (`telegram_auth.dart:46`) — `toString() => 'TelegramSignInFailed($message)'` | хардкод (кандидат) | НЕ находка: это `toString()` внутреннего исключения плагина, в UI не попадает — экран показывает `l10n.signInTelegramFailed` (см. `sign_in_controller.dart`/`sign_in_screen.dart`). Класс «сообщение видит только разработчик». |
| 3 | Django `TextChoices` — `OutcomeEnum` labels («Впереди», «Не состоялась», «Победа хозяев», …) в `backend/apps/fantasy/models.py:79-83` | хардкод (кандидат) | НЕ находка: это labels для админки Django (служебный экран, по всему репо не локализуется), в контракт уходит только код enum (`home`/`away`/`draw`/`skipped`/`upcoming`), мобильный клиент рисует их своими ключами `clubBattle*`/`form*`. |
| 4 | Полнота трёх локалей по ВСЕМ ключам ветки (не только последнего этапа) — сверка множеств ключей `app_kk.arb`/`app_ru.arb`/`app_en.arb` целиком (481 ключ в каждом) | неполная локаль | 0 расхождений в любую сторону (`kk-ru`, `kk-en`, `ru-en` — пустые множества). `clubBattle*` (12 ключей), `leaguePhase*` (2), `profileLevel*` (3), `signIn*`/`errorTelegram*` (4) — везде все три языка. |
| 5 | Паттерн `pickName` (этап 5, дефект «название ступени не переключалось с языком») — где ещё сервер отдаёт тройку `name_kk/name_ru/name_en` за этой неделей: клубы битвы, названия фаз, названия уровней | неполная локаль (кандидат) | Только уровень (`AccountLevel.nameKk/nameRu/nameEn`, `profile_screen.dart:153`) использует `pickName` — и это единственное место, которому он нужен: см. разбор ниже. |
| 6 | Динамическая склейка ключей (`t('x.' + code)`) в новых экранах и в `error_labels.dart` | динамический ключ | не найдено; `telegram_token_invalid` добавлен в `error_labels.dart:80` явной строкой `switch` — `'telegram_token_invalid' => l10n.errorTelegramTokenInvalid` |
| 7 | Плюрализация (`clubBattleFans`, `clubBattleSkipped`, `profileLevelPoints`, `profileLevelToNext`) | плюрализация | везде ICU `{n,plural,...}`: ru — `one/few/many/other`, kk — `one/other` совпадающие (верно: после числительного в казахском существительное не меняется), en — `one/other`. Ручных `n == 1 ? ... : ...` нет |
| 8 | Форматирование чисел без локали в новых виджетах (`club_battle_table.dart` — места/очки) | формат без локали | `plainPoints(row.place, locale)` — локаль берётся из `l10n.localeName` явно, не голый `toString()`/`Intl` без аргумента |
| 9 | Казахские глифы (ә, ғ, қ, ң, ө, ұ, ү, һ, і) в новых строках, включая правки user-review (`errorTelegramTokenInvalid`, `signInTelegramFailed`, месяцы фаз, названия уровней) | — | глифы на месте: «сәтсіз», «Клубтар шайқасы», «Қосалқы құрам», «Негізгі құрам», «Қыркүйек» и т.д. — не транслит и не ru-заглушка |
| 10 | Разметка под самый длинный язык (testWidth 360) — заголовок «Клубтар шайқасы» (`AppBar`), лента фаз/туров (`ChipStrip`/`PhaseSwitch`), имена клубов в таблице битвы и строках встреч | разметка | `ChipStrip` — горизонтальный скролл без фиксированной ширины чипа, длинные подписи («Қыркүйек», «Желтоқсан») не обрезаются, а уезжают за край с прокруткой (дизайн, не баг). Имена клубов — везде `Expanded` + `maxLines`/`overflow: ellipsis` (`club_battle_table.dart:147-154`, `club_meeting_row.dart:83-95`, `club_meeting_card.dart:154-162`) — осознанное усечение полного названия многоточием, задокументировано в коде (`club_meeting_row.dart:86-88`), не немой обрыв |

## Пункт 2 задания разобран подробно — `pickName` не только там, где нашли баг

Причина дефекта этапа 5 (`STAGES.md`, `cac94c8`): `meProvider`/`MeController.build()`
зависит только от `sessionProvider`, а НЕ от `languageProvider` (`profile_providers.dart:36-41`)
— переключатель языка стоит на том же экране, что и уровень, и без `pickName` готовое
`name` с сервера осталось бы на прежнем языке до следующего явного запроса профиля.

Проверены остальные места недели с тройкой `name_kk/name_ru/name_en`:

- **Клубы битвы** (`ClubBattleRow.club`/`ClubSide.club`, `RoundClubBattle`) — контракт
  везёт клуб ИДЕНТИФИКАТОРОМ, а не именем (`club_battle.dart:18-23`, комментарий в коде это
  явно объясняет), имя резолвится через `teamsProvider`/справочник — тот самый провайдер,
  который зависит от языка и перезапрашивает ответ при смене (тот же механизм, что у
  `matches_providers`/`catalog_providers`, упомянутых в докстринге `pickName`). `pickName`
  здесь не нужен вообще — тройка `name_kk/name_ru/name_en` до клиента в ответе битвы не
  едет.
- **Названия фаз** (`FantasyPhase.name/nameKk/nameRu/nameEn`, `phase_switch.dart:49`
  — `label: phase.name`) — используется готовое `name`, БЕЗ `pickName`. Проверено, чем это
  отличается от профиля: `PhaseSwitch` берёт фазы из `fantasySeriesProvider`
  (`price_list_providers.dart:23-45`), чей `build()` смотрит `priceListRepositoryProvider`,
  а тот явно зависит от языка — `languageCode: ref.watch(languageProvider).code`
  (`price_list_providers.dart:18`). Значит `FantasySeriesController.build()` пересобирается
  при смене языка и перечитывает ответ (`CacheFirstLoad.loadCacheFirst()` — кеш показывается
  сразу, сеть с новым `Accept-Language` догоняет в фоне и подменяет состояние). Это ровно тот
  «обычный» случай из докстринга `pickName` («провайдер данных зависит от языка и
  перезапрашивает ответ при переключении»), а не исключение профиля — `pickName` здесь не
  нужен по построению, а не по недосмотру. Единственная оговорка: как и у любого
  `CacheFirstLoad`-провайдера (туры, матчи, прайс-лист — не специфично для этой недели), при
  самой смене языка на экране лиг возможен короткий кадр со старым кешем до ответа сети;
  это существующий паттерн всего приложения, а не новый дефект недели, и вне узкой темы
  i18n-хардкода/неполных локалей.
- **Уровень** (`AccountLevel`) — единственное потребление в `profile_screen.dart:153-158`,
  уже через `pickName`. Второго места, где `AccountLevel.nameKk/nameRu/nameEn` читается
  напрямую, в дереве кода нет (`grep -rln AccountLevel mobile/lib mobile/test` — только
  `profile_screen.dart` и generated-модели).

Вывод: паттерн применён именно там, где он нужен по логике (эксепшн только у
некеширующего, не зависящего от языка профиля), а не только там, где нашли конкретный баг —
остальные два места («клубы битвы», «фазы») в `pickName` не нуждаются, и это подтверждено
проверкой кода провайдеров, а не предположением.

## Сводка по языкам

- kk / ru / en: **0 расхождений** — 481/481/481 ключ, множества идентичны в обе стороны.
- Ключи недели с полным покрытием трёх языков: `signInOr`, `signInWithTelegram`,
  `signInTelegramFailed`, `errorTelegramTokenInvalid`, `leaguePhaseWholeSeries`,
  `leaguePhaseRounds`, `clubBattleTitle`, `clubBattleEntryBody`, `clubBattleMyMeeting`,
  `clubBattleOtherMeetings`, `clubBattleRoundMeetings`, `clubBattleTable`, `clubBattleFans`,
  `clubBattleSkipped`, `clubBattleUpcoming`, `clubBattleOpenMatch`, `clubBattleClubIdle`,
  `clubBattleEmptyTitle`, `clubBattleEmptyBody`, `clubBattleNoClubTitle`,
  `clubBattleNoClubBody`, `clubBattleNoClubAction`, `profileLevelPoints`,
  `profileLevelToNext`, `profileLevelTop` — 25 ключей, во всех трёх файлах.
- Backend: имена фаз (`setup_fantasy_phases.py`, 12 месяцев) и уровней
  (`setup_fantasy_levels.py`, 5 ступеней) заполнены по трём полям без пропусков; казахские
  имена не транслит и не копия русских («Қосалқы құрам» вместо кальки «Резерв» — решение
  задокументировано в коде ради связки с существующими игровыми терминами
  `pointsBench`/`errorSquadBench`).

## Осознанно не переводится

- `TelegramSignInFailed($message)` (`telegram_auth.dart:46`) — `toString()` внутреннего
  исключения, разработческий след, до экрана не доходит.
- Labels `OutcomeEnum` в Django `TextChoices` (`backend/apps/fantasy/models.py`) — только для
  админки; контракт отдаёт код enum, копию строит клиент своими ключами.
- Полное имя клуба усекается многоточием (`maxLines: 1/2`, `TextOverflow.ellipsis`) в таблице
  битвы, строках чужих встреч и карточке своей встречи — явное решение недели 12 (комментарий
  в `club_meeting_row.dart:86-88`), не обрыв разметки.
- Транзиентный кадр со старым языком в `CacheFirstLoad`-провайдерах при переключении языка —
  существующее для всего приложения поведение кеш-сначала-потом-сеть, не введено этой неделей
  и не тема хардкода/неполноты локали.

## Что смотрел (для протокола)

- `git diff a87ef53 HEAD --stat -- mobile backend` (121 файл) и точечно каждый файл с
  пользовательским текстом или новой моделью `name_*`.
- Все три ARB целиком (`python3 -c "json.load(...)"`, множества ключей) — не только diff-хуки.
- `mobile/lib/core/l10n/app_language.dart` (`pickName`), `error_labels.dart`, провайдеры
  `profile_providers.dart`, `price_list_providers.dart`, `club_battle_providers.dart`,
  `catalog_providers.dart` — чтобы отличить «провайдер зависит от языка» от исключения
  профиля, а не предположить.
- `backend/apps/fantasy/models.py` (`LocalizedNameModel`), `backend/apps/models_base.py`
  (`localized_name`, `get_language`), `backend/apps/fantasy/serializers.py`
  (`FantasyPhaseSerializer`, `FantasySeriesSerializer`), management-команды
  `setup_fantasy_phases.py`/`setup_fantasy_levels.py`.
- Виджеты: `club_battle_screen.dart`, `club_battle_table.dart`, `club_meeting_card.dart`,
  `club_meeting_row.dart`, `phase_switch.dart`, `chip_strip.dart`, `result_badge.dart`,
  `score_text.dart`, `sign_in_screen.dart`, `telegram_auth.dart`, `profile_screen.dart`,
  `league_screen.dart`, на предмет хардкода, `Intl`/форматирования и разметки под казахский
  текст.
